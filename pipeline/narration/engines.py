"""TTS engines behind one interface, so Andrew (Phase 0) can be swapped for the ElevenLabs clone (Phase 1).

Each engine returns MP3 bytes and word boundaries [(text, start_s, end_s)] in the spoken text.
"""
import asyncio
import socket
import time

import aiohttp
import edge_tts
from edge_tts.exceptions import NoAudioReceived

# GOTCHAS (2026-10-18): this PC's IPv6 route resets Microsoft's speech service now and then, as it does Hugging Face's
# (pipeline/hf_ipv4.py): its host resolves over IPv4 only. Every other host is left alone.
_EDGE_HOSTS = ("speech.platform.bing.com",)
_orig_getaddrinfo = socket.getaddrinfo


def _getaddrinfo_ipv4_for_edge(host, port, family=0, type=0, proto=0, flags=0):
    h = host.decode("ascii", "ignore") if isinstance(host, bytes) else host
    if family in (0, socket.AF_UNSPEC) and isinstance(h, str) and any(h == e or h.endswith("." + e)
                                                                       for e in _EDGE_HOSTS):
        family = socket.AF_INET
    return _orig_getaddrinfo(host, port, family, type, proto, flags)


if getattr(socket.getaddrinfo, "__name__", "") != "_getaddrinfo_ipv4_for_edge":
    socket.getaddrinfo = _getaddrinfo_ipv4_for_edge


class EdgeTTS:
    """Microsoft's neural voices through edge-tts. Free and keyless; word boundaries come with the audio."""
    name = "edge-tts"
    uses_neighbours = False                         # no request stitching, so neighbours stay out of the cache key
    output_format = "audio-24khz-48kbitrate-mono-mp3"

    def __init__(self, voice="en-US-AndrewNeural", rate="+0%", pitch="+0Hz", volume="+0%"):
        self.voice, self.rate, self.pitch, self.volume = voice, rate, pitch, volume

    def key_fields(self):
        return {"engine": self.name, "voice": self.voice, "rate": self.rate, "pitch": self.pitch,
                "volume": self.volume, "output_format": self.output_format}

    def synth(self, spoken_text, attempts=6):
        for i in range(attempts):                   # the online service drops connections and answers empty now and
            try:                                    # then (NoAudioReceived, GOTCHAS 2026-10-18)
                return asyncio.run(self._synth(spoken_text))
            except (aiohttp.ClientError, NoAudioReceived):
                if i == attempts - 1:
                    raise
                time.sleep(2 * (i + 1))

    async def _synth(self, text):
        comm = edge_tts.Communicate(text, self.voice, rate=self.rate, pitch=self.pitch, volume=self.volume,
                                    boundary="WordBoundary")
        audio, words = bytearray(), []
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                audio += chunk["data"]
            elif chunk["type"] == "WordBoundary":
                s = chunk["offset"] / 1e7               # 100 ns ticks
                words.append((chunk["text"], round(s, 3), round(s + chunk["duration"] / 1e7, 3)))
        return bytes(audio), words


class ElevenLabs:
    """David's clone (R94) through ElevenLabs' own API: `with-timestamps` returns the audio with a time for every
    character of the text sent, which become the word boundaries. Request stitching: the neighbouring lines go along
    as previous_text and next_text, as context (not billed, and not part of the cache key: R99).

    Eleven v4 (R260): use_pvc_as_ivc (the instant version of the professional clone, which is trained for v2 only),
    a seed, and an audio tag sent at the start of every request ("[warm, upbeat teaching tone]": not spoken, but
    billed). A pronunciation entry's "ipa" (pipeline.narration.phonemes) is sent as inline IPA ("/iˈɑːtə/") on a
    model that reads it (IPA_MODELS) in place of its plain stand-in; any other model says the stand-in. The tag and the
    IPA reach ElevenLabs only: the spoken text (the aligner's, the cache key's spoken_text, the display mapping) keeps
    the stand-in, and the word boundaries come back in that text. Each new setting is in the cache key only when set,
    so every key made without them (Section A, R195) is unchanged.

    tail_tag (R536, proposal B of 2026-11-09): an audio tag sent after every request's text ("[short pause]"), so the
    clip doesn't stop on its last word (S12: v4 returned a fifth of its clips with no trailing silence, three of them
    cut mid-consonant). Not spoken; billed (about 14 characters). Its characters are dropped from the alignment like
    the lead's; the build trims the silence it leaves (pipeline.narration.tailtrim)."""
    name = "elevenlabs"
    uses_neighbours = True
    billed = True                  # its calls cost units: build.py's --estimate and --max-units apply
    URL ="https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format={fmt}"
    # inline IPA between forward slashes: Eleven v4's own (ElevenLabs' best practices, 2026-10); SSML <phoneme> tags
    # don't work on v4, and Multilingual v2 reads neither (research/voice_ab_20261027/audition_v4/README.md)
    IPA_MODELS = ("eleven_v4", "eleven_v4_turbo")

    def __init__(self, voice, model="eleven_multilingual_v2", output_format="mp3_44100_128", voice_settings=None,
                 use_pvc_as_ivc=None, seed=None, tag=None, tail_tag=None):
        self.voice, self.model, self.output_format, self.voice_settings = voice, model, output_format, voice_settings
        for name, t, eg in (("tag", tag, "[warm, upbeat teaching tone]"), ("tail_tag", tail_tag, "[short pause]")):
            if t is not None and not (isinstance(t, str) and t.startswith("[") and t.endswith("]")
                                      and t[1:-1].strip() and "[" not in t[1:-1] and "]" not in t[1:-1]):
                raise ValueError(f"{name} {t!r}: one audio tag, words in square brackets, such as '{eg}'")
        if seed is not None and not (type(seed) is int and 0 <= seed <= 4294967295):      # (True is an int too)
            raise ValueError(f"seed {seed!r}: an integer from 0 to 4294967295")
        self.use_pvc_as_ivc, self.seed, self.tag, self.tail_tag = use_pvc_as_ivc, seed, tag, tail_tag
        self.last_cost = None          # the last call's character-cost header (units charged), when it sent one

    def key_fields(self):
        fields = {"engine": self.name, "voice": self.voice, "model": self.model, "output_format": self.output_format,
                  "voice_settings": self.voice_settings}
        fields.update({k: v for k, v in (("use_pvc_as_ivc", self.use_pvc_as_ivc), ("seed", self.seed),
                                         ("tag", self.tag), ("tail_tag", self.tail_tag)) if v is not None})
        return fields

    @property
    def lead(self):
        """What goes before every request's text: the tag and a space, or nothing."""
        return f"{self.tag} " if self.tag else ""

    @property
    def trail(self):
        """What goes after every request's text: a space and the tail tag, or nothing (R536)."""
        return f" {self.tail_tag}" if self.tail_tag else ""

    def render(self, spoken, subs=()):
        """(text, back): the text sent for `spoken` (the tag aside), each (start, end, ipa) of subs as /ipa/ on a model
        in IPA_MODELS, and back[i], the spoken range (a, b) that the text's character i stands for."""
        if not subs or self.model not in self.IPA_MODELS:
            return spoken, None
        out, back, pos = [], [], 0
        for s0, s1, ipa in sorted(subs):
            if s0 < pos:
                raise ValueError(f"phoneme stand-ins overlap at {s0} in {spoken!r}")
            form = f"/{ipa}/"
            out += [spoken[pos:s0], form]
            back += [(i, i + 1) for i in range(pos, s0)] + [(s0, s1)] * len(form)
            pos = s1
        out.append(spoken[pos:])
        back += [(i, i + 1) for i in range(pos, len(spoken))]
        return "".join(out), back

    def voice_text(self, spoken, subs=()):
        """The text sent for `spoken`, the tag aside (the cache key's voice_text when it isn't the spoken text)."""
        return self.render(spoken, subs)[0]

    def synth(self, spoken_text, previous_text=None, next_text=None, attempts=3, subs=()):
        import base64
        import json
        import urllib.error
        import urllib.request
        from pipeline.config import get_section
        text, back = self.render(spoken_text, subs)
        body = {"text": self.lead + text + self.trail, "model_id": self.model, "previous_text": previous_text,
                "next_text": next_text, "use_pvc_as_ivc": self.use_pvc_as_ivc, "seed": self.seed}
        if self.voice_settings:
            body["voice_settings"] = self.voice_settings
        req = urllib.request.Request(self.URL.format(voice=self.voice, fmt=self.output_format),
                                     data=json.dumps({k: v for k, v in body.items() if v is not None}).encode("utf-8"),
                                     headers={"xi-api-key": get_section("elevenlabs")["api_key"],
                                              "Content-Type": "application/json"})
        self.last_cost = None
        for i in range(attempts):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    res = json.loads(r.read())
                    self.last_cost = self.cost_header(getattr(r, "headers", None))
                break
            except urllib.error.HTTPError as e:            # rate limit or a server error: try again; else report
                if e.code not in (429, 500, 502, 503, 504) or i == attempts - 1:
                    raise RuntimeError(f"ElevenLabs {e.code}: {e.read().decode('utf-8', 'replace')[:300]}") from None
            except urllib.error.URLError:
                if i == attempts - 1:
                    raise
            time.sleep(2 * (i + 1))
        audio = base64.b64decode(res["audio_base64"])
        alignment = res.get("alignment")
        if not isinstance(alignment, dict) or not alignment.get("characters"):
            # the clip is paid for: hand it back to be kept, with no engine word times (None), never raise here
            print("  WARNING ElevenLabs answered without character times (no alignment); the clip is kept")
            return audio, None
        if not self.lead and not self.trail and back is None:   # the text sent is the spoken text: as before R260
            return audio, self.words(alignment)
        return audio, self.words(self.to_spoken(alignment, spoken_text, text, back, self.lead, self.trail))

    @staticmethod
    def cost_header(headers):
        """The units a call was charged (its character-cost header), or None."""
        try:
            v = headers.get("character-cost") if headers is not None else None
            return int(v) if v not in (None, "") else None
        except (TypeError, ValueError):
            return None

    def account(self):
        """The account's character count, limit, tier and next reset from the free GET /v1/user/subscription, or None
        if it can't be read. Nothing is charged."""
        import json
        import urllib.request
        from pipeline.config import get_section
        try:
            req = urllib.request.Request("https://api.elevenlabs.io/v1/user/subscription",
                                         headers={"xi-api-key": get_section("elevenlabs")["api_key"]})
            with urllib.request.urlopen(req, timeout=30) as r:
                s = json.loads(r.read())
            return {k: s.get(k) for k in ("tier", "character_count", "character_limit",
                                          "next_character_count_reset_unix")}
        except Exception as e:                             # an estimate goes on without it
            print(f"  (the account's units couldn't be read: {type(e).__name__})")
            return None

    @staticmethod
    def to_spoken(alignment, spoken, text, back, lead="", trail=""):
        """The alignment of what was sent (lead, text, trail) -> an alignment of the spoken text: the lead's and the
        trail's characters dropped, an IPA form's characters given to its stand-in (each of the stand-in's characters
        the form's whole span). An alignment that isn't of the text sent (never seen) gives no characters, with a
        warning, rather than lose a clip already paid for: the aligner times it (R227)."""
        chars = alignment["characters"]
        if "".join(chars) != lead + text + trail:
            print(f"  WARNING ElevenLabs' alignment isn't of the text sent ({''.join(chars)[:60]!r}); no engine word "
                  "times for this clip")
            return {"characters": [], "character_start_times_seconds": [], "character_end_times_seconds": []}
        t0s = alignment["character_start_times_seconds"][len(lead):]
        t1s = alignment["character_end_times_seconds"][len(lead):]
        back = back or [(i, i + 1) for i in range(len(spoken))]
        s, e = [None] * len(spoken), [None] * len(spoken)
        for (a, b), t0, t1 in zip(back, t0s, t1s):
            for i in range(a, b):
                s[i] = t0 if s[i] is None else min(s[i], t0)
                e[i] = t1 if e[i] is None else max(e[i], t1)
        return {"characters": list(spoken), "character_start_times_seconds": s, "character_end_times_seconds": e}

    @staticmethod
    def words(alignment):
        """Character times -> [(word, start_s, end_s)], a word being a run of characters between spaces."""
        out, cur = [], None
        for ch, t0, t1 in zip(alignment["characters"], alignment["character_start_times_seconds"],
                              alignment["character_end_times_seconds"]):
            if ch.isspace():
                if cur:
                    out.append(tuple(cur))
                cur = None
            elif cur:
                cur[0], cur[2] = cur[0] + ch, t1
            else:
                cur = [ch, t0, t1]
        if cur:
            out.append(tuple(cur))
        return [(w, round(a, 3), round(b, 3)) for w, a, b in out]


ENGINES = {"edge-tts": EdgeTTS, "elevenlabs": ElevenLabs}


def make(voice_cfg):
    """voice.json -> engine. Keys starting with label_pause (the respeller's), sentence_pause (the build's check),
    word_timing (pipeline.narration.timing, R227) or note (a remark for the reader) are not the engine's, and stay out
    of the cache key."""
    cfg = {k: v for k, v in voice_cfg.items()
           if not k.startswith(("label_pause", "sentence_pause", "word_timing", "note"))}
    return ENGINES[cfg.pop("engine")](**cfg)
