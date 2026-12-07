"""faster-whisper on the GPU when it works there, else on the CPU (int8) as before.

The GPU here (an RTX 5060 Ti) needs CUDA 12's cuBLAS, which ctranslate2 doesn't ship: pip's `nvidia-cublas-cu12`
(installed 2026-11-07 in the system Python), its bin folder added to the DLL search path below. A model that loads on
the GPU can still fail on its first decode when a library is missing, so the GPU is proved on a second of silence
(beam 5, as the callers decode) before it's used. David's review of 2026-11-07 (two hours of speech): 85 s on the GPU,
where the CPU takes several times that.

AIDV_WHISPER_DEVICE: unset (or auto) tries the GPU and falls back to the CPU, saying why in one printed line (Fable's
R108 S1: the fallback is a 10x slowdown); cpu forces the CPU; cuda raises instead of falling back, so a GPU failure
can be read when it happens. Any other value is refused.

A GPU error after the probe (VRAM taken by OBS, Premiere or another session's Whisper: Fable's S2) is a decode's, not a
load's: Listener.run hears that clip again on the CPU, and every later one, loaded once (not with cuda)."""
import os
import re

import numpy as np

# a GPU's error, not a full disk's or the Hub's (Fable's N1: "device" matched "No space left on device"); "compute
# type" is ctranslate2's "do not support efficient float16 computation" on a card without float16
GPU_ERROR = re.compile(r"cuda|cublas|cudnn|nvrtc|out of memory|compute type", re.I)
DEVICES = ("auto", "cpu", "cuda")
_ADDED = set()


def _cuda_dlls():
    """pip's CUDA libraries (nvidia-cublas-cu12, nvidia-cuda-nvrtc-cu12) on the DLL search path, once a process.
    os.add_dll_directory's handle is dropped on purpose: the folder stays added until the handle is closed."""
    try:
        import nvidia
    except ImportError:
        return
    for base in list(getattr(nvidia, "__path__", [])):
        for sub in ("cublas", "cuda_nvrtc"):
            b = os.path.join(base, sub, "bin")
            if b in _ADDED or not os.path.isdir(b):
                continue
            _ADDED.add(b)
            try:
                os.add_dll_directory(b)
            except (OSError, AttributeError):        # (not Windows)
                pass
            if b not in os.environ.get("PATH", "").split(os.pathsep):
                os.environ["PATH"] = b + os.pathsep + os.environ.get("PATH", "")


def _gpus():
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count()
    except Exception:                               # an old or CPU-only ctranslate2
        return 0


def _why(err):
    """An exception as a reason: its class and its message's first line."""
    first = (str(err).strip().splitlines() or [""])[0]
    return f"{type(err).__name__}: {first[:200]}"


def _say(text):
    print(f"  whisper: {text}", flush=True)


def wanted():
    """AIDV_WHISPER_DEVICE as auto, cpu or cuda; any other value raises (Fable's N6: "gpu" was silently auto)."""
    d = os.environ.get("AIDV_WHISPER_DEVICE", "").strip().lower() or "auto"
    if d not in DEVICES:
        raise ValueError(f"AIDV_WHISPER_DEVICE={d!r}: use auto, cpu or cuda (or leave it unset)")
    return d


def _probe(m):
    """A second of silence decoded, as the callers decode: a CUDA library missing at decode time fails here."""
    segs, _ = m.transcribe(np.zeros(16000, dtype=np.float32), language="en", beam_size=5)
    list(segs)                                      # the decode runs here, not in transcribe


def model(name, device=None):
    """(WhisperModel, "cuda" or "cpu") for the model name. device (default AIDV_WHISPER_DEVICE): auto tries the GPU,
    and only a GPU failure (GPU_ERROR at the load, any error in the probe) falls back to the CPU, printed with its
    reason; cpu loads the CPU; cuda raises a GPU failure. Any other error in loading (the model not cached, the Hub
    offline) is raised, once."""
    want = (device or wanted()).lower()
    if want not in DEVICES:
        raise ValueError(f"device={device!r}: use auto, cpu or cuda")
    if want == "auto":                              # a take records (pipeline.ml.gpu): the CPU, so OBS keeps the GPU
        from pipeline.ml import gpu
        if gpu.device("cuda") == "cpu":
            want = "cpu"
    if want != "cpu":
        _cuda_dlls()                                # before ctranslate2 is imported (Fable's N2)
    from faster_whisper import WhisperModel
    if want != "cpu":
        n, m = _gpus(), None
        try:
            if n < 1:
                raise RuntimeError("no CUDA device that ctranslate2 can see")
            m = WhisperModel(name, device="cuda", compute_type="float16")
        except Exception as err:                    # ctranslate2's and the Hub's own classes
            if want == "cuda" or not GPU_ERROR.search(str(err)):
                raise
            _say(f"GPU not used ({_why(err)}); the CPU instead")
        if m is not None:
            try:
                _probe(m)
                return m, "cuda"
            except Exception as err:                # a CUDA library missing at decode time, or no headroom
                if want == "cuda":
                    raise
                _say(f"GPU not used ({_why(err)}); the CPU instead")
            m = None                                # its VRAM released
    return WhisperModel(name, device="cpu", compute_type="int8"), "cpu"


class Listener:
    """A model loaded once (model()) that moves to the CPU, once, when the GPU fails on a decode (Fable's S2): the
    model on the GPU, the error a GPU's (GPU_ERROR), the device asked for not cuda. run(fn): fn(WhisperModel) must
    finish the decode (join the segments) inside it."""

    def __init__(self, name, device=None):
        self.name, self.lost = name, None
        self.want = (device or wanted()).lower()
        self.model, self.device = model(name, self.want)

    def cpu_instead(self, err):
        return self.device == "cuda" and self.want != "cuda" and bool(GPU_ERROR.search(str(err)))

    def run(self, fn):
        if self.model is None:
            raise RuntimeError(f"no model since the GPU failed ({self.lost})")
        try:
            return fn(self.model)
        except Exception as err:
            if not self.cpu_instead(err):
                raise
            why = _why(err)
        self.model = None                           # (outside the except: the GPU model's VRAM released now)
        _say(f"the GPU failed on a decode ({why}); this one and the rest on the CPU")
        try:
            self.model, self.device = model(self.name, device="cpu")
        except Exception as err:
            self.lost = f"{why}; the CPU model didn't load: {_why(err)}"
            raise
        return fn(self.model)
