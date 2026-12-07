"""A privacy blur added to a built final without rebuilding its cut (R116, R195): a copy of the final's project gets
the blur as its own clips in the source nest, one per piece of the recording it spans, on a Privacy blurs track
that is free over that span. The recording, the approved cut and every other clip stay as they are.

    python tools/final_blur.py plan   <job.json>   # the pieces, their blurred crops (pipeline.edit.premiere.blur_media)
    python tools/final_blur.py build  <job.json>   # copy the project into the job's new folder, place the clips, save
    python tools/final_blur.py export <job.json>   # the final sequence as H.264 with the job's preset, into the folder
    python tools/final_blur.py verify <job.json>   # against the published export: length, sound, every frame outside
                                                   # the box, the box unreadable (OCR, the reference as the control);
                                                   # checks/verify.json, exit 1 on any failed gate

Why not the pipeline's own route: a manual finding in privacy_report.json reaches an edit through plan.py and
pipeline.edit.premiere, which write a new review XML and project, i.e. a rebuilt cut; Section A's cut is final
(R195), and David's saved project is what the published video was exported from. So the same blur media
(blur_media: a blurred crop of the same recording frames, frame-sized, transparent around the box, with handles)
go into a copy of that project, in the same place R116 puts them: the source nest, above the recording, below the
cursor and marks, so they follow the camera.

job.json: {"from_prproj", "out" (a new folder), "approved_xml" (the XML the approved cut was built from: its source
nest's recording pieces, checked against the project before anything changes), "source_nest", "full_nest",
"final_sequence", "nest_at_frame" (where the full nest starts on the final), "track" (a Privacy blurs track free
over the span), "bin", "fps", "width", "height", "recording" (raw.mp4), "blurs": [{"id", "why", "box" (recording px
x0 y0 x1 y1, x1 and y1 exclusive), "src_first", "src_last" (recording frames, inclusive), "track" (optional: this
blur's own track, e.g. the one its existing clips end on, else the job's)}], "export": {"preset", "file" (an absolute
path puts it outside the folder)}}. R104: build and export run only with no project open in Premiere, open only the job's own copy, and close
it; the build saves it only when every check passed.
"""
import json
import math
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.edit.ppro.bridge import BridgeError, call, ping   # noqa: E402

HANDLE = 30                                         # media either side of each piece (premiere.MASK_HANDLE_S at 30 fps)
PLAN = "blur_plan.json"


def url_path(url):
    p = unquote(urlparse(url).path)                 # file://localhost/D%3a/Videos/... -> /D:/Videos/...
    return str(Path(p.lstrip("/")))


def recording_pieces(xml, nest):
    """V1 of the approved XML's source nest: [{start, end, in, out, path, name}] in nest frames and media frames,
    and its transitions [(start, end)]."""
    root = ET.parse(xml).getroot()
    files = {f.get("id"): f.findtext("pathurl") for f in root.iter("file") if f.get("id") and f.findtext("pathurl")}
    seqs = [s for s in root.iter("sequence") if s.findtext("name") == nest]
    if len(seqs) != 1:
        raise SystemExit(f"{xml}: {len(seqs)} sequences named {nest!r}")
    v1 = seqs[0].find("media/video").findall("track")[0]
    pieces = []
    for c in v1.findall("clipitem"):
        f = c.find("file")
        url = files.get(f.get("id")) if f is not None else None
        pieces.append({"start": int(c.findtext("start")), "end": int(c.findtext("end")), "in": int(c.findtext("in")),
                       "out": int(c.findtext("out")), "path": url_path(url) if url else None,
                       "name": c.findtext("name")})
    trans = [(int(t.findtext("start")), int(t.findtext("end"))) for t in v1.findall("transitionitem")]
    return pieces, trans


def frame_count(mp4):
    import subprocess
    from pipeline.config import tool
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                          "stream=nb_read_packets", "-of", "csv=p=0", str(mp4)], capture_output=True, text=True,
                         check=True).stdout
    return int(out.strip().split(",")[0])


def lane_overlaps(placements):
    """Placements on the same track whose frames overlap, as text (none: [])."""
    out = []
    by = {}
    for p in placements:
        by.setdefault(p["track"], []).append(p)
    for track, ps in by.items():
        ps = sorted(ps, key=lambda p: p["start"])
        for p, q in zip(ps, ps[1:]):
            if q["start"] < p["end"]:
                out.append(f"{track}: {p['name']} {p['start']}-{p['end']} and {q['name']} {q['start']}-{q['end']}")
    return out


def plan(job):
    """Each blur's span on the source nest (the nest frames that show its recording frames, as one span), cut where
    the recording is cut, each piece with its blurred crop. Stills and transitions inside a span are not handled
    here (premiere.privacy_blurs does both); a span that meets one stops the plan."""
    from pipeline.edit.premiere import blur_media
    out, fps, W, H = Path(job["out"]), job["fps"], job["width"], job["height"]
    rec = Path(job["recording"])
    n_rec = frame_count(rec)
    pieces, trans = recording_pieces(job["approved_xml"], job["source_nest"])
    placements, spans = [], []
    for b in job["blurs"]:
        x0, y0, x1, y1 = b["box"]
        if not (0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H):
            raise SystemExit(f"blur {b['id']}: box {b['box']} isn't inside {W} x {H}")
        seen = job.get("verify", {})                       # what was measured on screen must sit inside the blur
        if not (b["src_first"] <= seen.get("visible_first", b["src_first"])
                and seen.get("visible_last", b["src_last"]) <= b["src_last"]):
            raise SystemExit(f"blur {b['id']}: {b['src_first']}-{b['src_last']} doesn't cover the visible frames "
                             f"{seen.get('visible_first')}-{seen.get('visible_last')}")
        hits = []
        for p in pieces:
            if p["path"] is None or Path(p["path"]).resolve() != rec.resolve():
                hold = re.search(r"hold_(\d+)\.png$", p["path"] or "")   # a freeze of one recording frame
                if hold and b["src_first"] <= int(hold.group(1)) <= b["src_last"]:
                    raise SystemExit(f"blur {b['id']}: freeze {p['name']} at nest {p['start']}-{p['end']} shows "
                                     f"recording frame {hold.group(1)}; stills aren't handled here")
                continue
            lo, hi = max(p["in"], b["src_first"]), min(p["out"], b["src_last"] + 1)
            if hi > lo:
                hits.append((p["start"] + lo - p["in"], p["start"] + hi - p["in"]))
        sped = [p for p in pieces if p["path"] and "speed_" in Path(p["path"]).name and hits
                and p["end"] >= min(h[0] for h in hits) and p["start"] <= max(h[1] for h in hits)]
        if sped:                                           # its recording frames aren't 1:1: never left unblurred
            raise SystemExit(f"blur {b['id']}: a sped-up piece ({sped[0]['name']}) meets the span; not handled here")
        if not hits:
            raise SystemExit(f"blur {b['id']}: the cut never shows recording frames {b['src_first']}-{b['src_last']}")
        a, z = min(h[0] for h in hits), max(h[1] for h in hits)
        if any(a < t1 and t0 < z for t0, t1 in trans):
            raise SystemExit(f"blur {b['id']}: a transition inside nest frames {a}-{z}; use premiere.privacy_blurs")
        mine = []
        for p in pieces:
            s0, s1 = max(a, p["start"]), min(z, p["end"])
            if s1 <= s0:
                continue
            if p["start"] < 0 or p["end"] < 0 or p["path"] is None or Path(p["path"]).resolve() != rec.resolve():
                raise SystemExit(f"blur {b['id']}: piece {p['name']} at {p['start']}-{p['end']} isn't the recording")
            m0 = p["in"] + s0 - p["start"]                # the recording frame under s0
            n = s1 - s0
            h0, h1 = min(HANDLE, m0), max(0, min(HANDLE, n_rec - (m0 + n)))
            mov = blur_media(rec, m0 - h0, h0 + n + h1, b["box"], b["id"], out / "privacy", fps, W, H)
            mine.append({"blur": b["id"], "name": f"blur {b['why']} ({b['id']})", "start": s0, "end": s1,
                         "in": h0, "out": h0 + n, "media": str(mov.resolve()), "media_frames": h0 + n + h1,
                         "src_first": m0, "src_last": m0 + n - 1, "track": b.get("track", job["track"])})
        spans.append({"id": b["id"], "nest_first": a, "nest_last": z - 1, "pieces": len(mine)})
        placements += mine
    clash = lane_overlaps(placements)
    if clash:                                          # a later overwriteClip would trim an earlier blur (Fable)
        raise SystemExit("blurs overlap on one track; give each its own \"track\": " + "; ".join(clash))
    doc = {"job": job, "spans": spans, "placements": placements,
           "expect_v1": [p for p in pieces if p["end"] > min(s["nest_first"] for s in spans) - 1
                         and p["start"] < max(s["nest_last"] for s in spans) + 2]}
    (out / PLAN).write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return doc


BUILD_JSX = r"""
(function (job) {
  if (!job.prproj) { throw new Error("no project path"); }
  if (app.projects.numProjects > 0) {
    throw new Error("a project is open in Premiere (" + app.projects[0].path + "); this runs only with none open");
  }
  if (!app.openDocument(job.prproj)) { throw new Error("Premiere wouldn't open " + job.prproj); }
  var p = app.project, r = { problems: [], placed: [] }, saved = false, i, k, c;
  var tpf = AIDV_TPS / job.fps;
  function fr(t) { return Math.round(Number(t.ticks) / tpf); }
  function norm(s) { return String(s || "").replace(/\//g, "\\").toLowerCase(); }
  function only(name) {
    var hit = [];
    for (var j = 0; j < p.sequences.numSequences; j++) { if (p.sequences[j].name === name) { hit.push(p.sequences[j]); } }
    if (hit.length !== 1) { throw new Error(hit.length + " sequences named " + name); }
    return hit[0];
  }
  function counts(s) {
    var o = [];
    for (var j = 0; j < s.videoTracks.numTracks; j++) { o.push(s.videoTracks[j].clips.numItems); }
    for (j = 0; j < s.audioTracks.numTracks; j++) { o.push(s.audioTracks[j].clips.numItems); }
    return o.join(",");
  }
  try {
    if (p.path !== job.prproj) { throw new Error("the open project is " + p.path + ", not " + job.prproj); }
    var src = only(job.source_nest), fin = only(job.final_sequence), full = only(job.full_nest);
    // the approved nest where the job says, from its first frame
    var at = null;
    for (i = 0; i < fin.videoTracks[0].clips.numItems; i++) {
      c = fin.videoTracks[0].clips[i];
      if (c.name === job.full_nest) { at = { start: fr(c.start), in_frame: fr(c.inPoint), end: fr(c.end) }; }
    }
    if (!at || at.start !== job.nest_at_frame || at.in_frame !== 0 || at.end <= job.nest_at_frame + job.span_end) {
      throw new Error("the approved nest isn't at frame " + job.nest_at_frame + " from 0 on the final, past the span: " +
                      JSON.stringify(at));
    }
    r.nest_on_final = at;
    // the chain the marker and the check assume: the camera nest at 0 from 0 in the full nest, the source in it
    var cam = only(job.camera_nest);
    function soleAtZero(s, name) {
      var t = s.videoTracks[0];
      if (t.clips.numItems !== 1 || t.clips[0].name !== name || fr(t.clips[0].start) !== 0 || fr(t.clips[0].inPoint) !== 0) {
        throw new Error(s.name + ": V1 isn't " + name + " alone, at 0 from 0");
      }
    }
    soleAtZero(full, job.camera_nest);
    soleAtZero(cam, job.source_nest);
    // the recording around the span, as the approved XML has it
    var v1 = src.videoTracks[0], got = [];
    for (i = 0; i < v1.clips.numItems; i++) {
      c = v1.clips[i];
      for (k = 0; k < job.expect_v1.length; k++) {
        var e = job.expect_v1[k];
        if (fr(c.start) === e.start) {
          got.push(e.start);
          var mp = c.projectItem ? c.projectItem.getMediaPath() : "";
          if (fr(c.end) !== e.end || (e.in < 100000 && fr(c.inPoint) !== e["in"]) || norm(mp) !== norm(e.path)) {
            r.problems.push("recording piece at " + e.start + ": " + fr(c.start) + "-" + fr(c.end) + " from " +
                            fr(c.inPoint) + " " + mp + "; the approved XML says " + e.end + " from " + e["in"] + " " + e.path);
          }
        }
      }
    }
    if (got.length !== job.expect_v1.length) {
      r.problems.push("recording pieces found " + got.length + " of " + job.expect_v1.length + ": " + got.join(","));
    }
    if (r.problems.length) { throw new Error(r.problems.join("; ")); }
    // each placement's track (its blur's, else the job's), free over it
    var lanes = {}, ln;
    for (k = 0; k < job.placements.length; k++) {
      ln = job.placements[k].track || job.track;
      if (!lanes[ln]) {
        for (i = 0; i < src.videoTracks.numTracks; i++) {
          if (src.videoTracks[i].name === ln) { lanes[ln] = { t: src.videoTracks[i], i: i, n: 0 }; }
        }
        if (!lanes[ln]) { throw new Error(job.source_nest + " has no track " + ln); }
        if (lanes[ln].t.isMuted()) { throw new Error(ln + " is switched off: a blur there would never export"); }
      }
      lanes[ln].n += 1;
      for (i = 0; i < lanes[ln].t.clips.numItems; i++) {
        c = lanes[ln].t.clips[i];
        if (fr(c.start) < job.placements[k].end && job.placements[k].start < fr(c.end)) {
          throw new Error(ln + " isn't free: " + c.name + " at " + fr(c.start) + "-" + fr(c.end));
        }
      }
    }
    r.track_index = {};
    var ref = null;                                    // an existing blur's media, for its alpha interpretation
    for (ln in lanes) {
      r.track_index[ln] = lanes[ln].i;
      for (i = 0; i < lanes[ln].t.clips.numItems && !ref; i++) {
        if (lanes[ln].t.clips[i].projectItem) { ref = lanes[ln].t.clips[i].projectItem; }
      }
    }
    var before = { src: counts(src), fin: counts(fin), full: counts(full) };
    // the media, into the project's own Privacy blurs bin
    var bin = null, root = p.rootItem;
    for (i = 0; i < root.children.numItems; i++) {
      if (root.children[i].type === ProjectItemType.BIN && root.children[i].name === job.bin) { bin = root.children[i]; }
    }
    if (!bin) { throw new Error("no bin " + job.bin); }
    var paths = [];
    for (k = 0; k < job.placements.length; k++) { paths.push(job.placements[k].media); }
    p.importFiles(paths, true, bin, false);
    function item(path) {
      for (var j = 0; j < bin.children.numItems; j++) {
        var ch = bin.children[j];
        if (ch.type === ProjectItemType.CLIP && norm(ch.getMediaPath()) === norm(path)) { return ch; }
      }
      return null;
    }
    if (ref) { r.ref_alpha = ref.getFootageInterpretation().alphaUsage; }
    for (k = 0; k < job.placements.length; k++) {
      var pl = job.placements[k], it = item(pl.media), tr = lanes[pl.track || job.track].t;
      if (!it) { throw new Error("not imported: " + pl.media); }
      if (ref) {
        var fi = it.getFootageInterpretation();
        if (fi.alphaUsage !== r.ref_alpha) { fi.alphaUsage = r.ref_alpha; it.setFootageInterpretation(fi); }
      }
      // a quarter frame in (Premiere floors a frame's seconds that fall a tick short), as aidvStageReview
      it.setInPoint((pl["in"] + 0.25) / job.fps, 4);
      if (pl.out >= pl.media_frames) { it.clearOutPoint(); } else { it.setOutPoint((pl.out + 0.25) / job.fps, 4); }
      var t = new Time();
      t.ticks = String(Math.round(pl.start * tpf));
      tr.overwriteClip(it, t);
      it.clearInPoint();
      it.clearOutPoint();
      var placed = null;
      for (i = 0; i < tr.clips.numItems; i++) { if (fr(tr.clips[i].start) === pl.start) { placed = tr.clips[i]; } }
      if (!placed) { r.problems.push("nothing placed at " + pl.start); continue; }
      try { placed.name = pl.name; } catch (eName) { r.notes = (r.notes || []).concat(["name not set: " + eName]); }
      var g = { start: fr(placed.start), end: fr(placed.end), in_frame: fr(placed.inPoint), name: placed.name,
                alpha: it.getFootageInterpretation().alphaUsage };
      for (i = 0; i < placed.components.numItems; i++) {
        var cm = placed.components[i];
        if (cm.displayName === "Motion") {
          for (var q = 0; q < cm.properties.numItems; q++) {
            if (cm.properties[q].displayName === "Scale") { g.scale = cm.properties[q].getValue(); }
            if (cm.properties[q].displayName === "Position") { g.position = cm.properties[q].getValue(); }
          }
        }
      }
      if (g.end !== pl.end || g.in_frame !== pl["in"]) {
        r.problems.push("placed " + g.start + "-" + g.end + " from " + g.in_frame + "; wanted " + pl.start + "-" + pl.end +
                        " from " + pl["in"]);
      }
      if (g.scale !== 100) { r.problems.push(pl.media + " came in at Scale " + g.scale); }
      var cx = (g.position && g.position[0] > 2) ? src.frameSizeHorizontal / 2 : 0.5;   // pixels or fractions
      var cy = (g.position && g.position[0] > 2) ? src.frameSizeVertical / 2 : 0.5;     // (aidvClipMotion)
      if (!g.position || Math.abs(g.position[0] - cx) > 1e-3 || Math.abs(g.position[1] - cy) > 1e-3) {
        r.problems.push(pl.media + " came in at Position " + g.position + ", not the frame's centre");
      }
      r.placed.push(g);
    }
    // every placement still whole once all are in (a later one must not have trimmed an earlier one)
    for (k = 0; k < job.placements.length; k++) {
      var pw = job.placements[k], lane = lanes[pw.track || job.track].t, whole = false;
      for (i = 0; i < lane.clips.numItems; i++) {
        c = lane.clips[i];
        if (fr(c.start) === pw.start && fr(c.end) === pw.end && fr(c.inPoint) === pw["in"]) { whole = true; }
      }
      if (!whole) { r.problems.push("after placing, " + pw.name + " isn't " + pw.start + "-" + pw.end + " any more"); }
    }
    // nothing else moved: every other track's clip count, and the target track's by the placements
    var after = { src: counts(src), fin: counts(fin), full: counts(full) };
    var want = before.src.split(",");
    for (ln in lanes) { want[lanes[ln].i] = String(Number(want[lanes[ln].i]) + lanes[ln].n); }
    if (after.src !== want.join(",")) { r.problems.push("source nest tracks " + before.src + " -> " + after.src); }
    if (after.fin !== before.fin) { r.problems.push("final tracks " + before.fin + " -> " + after.fin); }
    if (after.full !== before.full) { r.problems.push("full nest tracks " + before.full + " -> " + after.full); }
    r.tracks = { before: before, after: after };
    if (r.problems.length) { throw new Error(r.problems.join("; ")); }
    for (k = 0; k < job.markers.length; k++) {         // R106, R116: a marker where each blur starts on the final
      var m = fin.markers.createMarker(job.markers[k].t);
      m.name = job.markers[k].name;
      m.comments = job.markers[k].comment;
    }
    p.save();
    saved = true;
    r.project = p.path;
    r.frames = Math.round(Number(fin.end) / tpf);
  } finally {
    for (i = app.projects.numProjects - 1; i >= 0; i--) {
      if (app.projects[i].path === job.prproj) { app.projects[i].closeDocument(false, false); }
    }
  }
  r.saved = saved;
  return r;
})(%s)
"""


OPEN_JSX = r"""
(function (prproj) {
  if (!prproj) { throw new Error("no project path"); }
  if (app.projects.numProjects > 0) {
    throw new Error("a project is open in Premiere (" + app.projects[0].path + "); this runs only with none open");
  }
  if (!app.openDocument(prproj)) { throw new Error("Premiere wouldn't open " + prproj); }
  if (app.project.path !== prproj) {     // none was open before: whatever is open now, this call opened
    var was = app.project.path;
    for (var k = app.projects.numProjects - 1; k >= 0; k--) { app.projects[k].closeDocument(false, false); }
    throw new Error("the project opened as " + was);
  }
  return true;
})(%s)
"""

EXPORT_JSX = r"""
(function (job) {
  if (!job.prproj || !job.target || !job.preset) { throw new Error("an empty path in " + JSON.stringify(job)); }
  if (app.projects.numProjects !== 1 || app.project.path !== job.prproj) {
    throw new Error("the job's project isn't the one open project");
  }
  var r = {}, i, hit = [];
  for (i = 0; i < app.project.sequences.numSequences; i++) {
    if (app.project.sequences[i].name === job.sequence) { hit.push(app.project.sequences[i]); }
  }
  if (hit.length !== 1) { throw new Error(hit.length + " sequences named " + job.sequence); }
  var s = hit[0];
  app.project.openSequence(s.sequenceID);
  r.frames = Math.round(Number(s.end) / (AIDV_TPS / job.fps));
  r.said = s.exportAsMediaDirect(job.target, job.preset, 0);
  return r;
})(%s)
"""

CLOSE_JSX = r"""
(function (prproj) {
  for (var i = app.projects.numProjects - 1; i >= 0; i--) {
    if (app.projects[i].path === prproj) { app.projects[i].closeDocument(false, false); }
  }
  return app.projects.numProjects;
})(%s)
"""
SETTLE_S = 60                                       # after opening, before exporting: Premiere loads media meanwhile
TRIES = 3                                           # exports in the one open project until no Media pending card


def tc(frame, fps):
    s, f = divmod(int(frame), int(fps))
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}:{f:02d}"


def build(job):
    out = Path(job["out"])
    doc = json.loads((out / PLAN).read_text(encoding="utf-8"))
    prproj = out / Path(job["from_prproj"]).name
    if prproj.exists():
        raise SystemExit(f"{prproj} exists: build into a new folder (R104)")
    fps = job["fps"]
    markers = [{"t": (s["nest_first"] + job["nest_at_frame"]) / fps, "name": "Privacy blur (R116)",
                "comment": f"{s['id']}: {next(b['why'] for b in job['blurs'] if b['id'] == s['id'])}, "
                           f"{tc(s['nest_first'] + job['nest_at_frame'], fps)} to "
                           f"{tc(s['nest_last'] + job['nest_at_frame'], fps)} (last frame); its clips are on "
                           f"\"{job['source_nest']}\", track "
                           f"{next(b.get('track', job['track']) for b in job['blurs'] if b['id'] == s['id'])}"}
               for s in doc["spans"]]
    payload = {"prproj": str(prproj.resolve()), "fps": fps, "source_nest": job["source_nest"],
               "full_nest": job["full_nest"], "final_sequence": job["final_sequence"],
               "nest_at_frame": job["nest_at_frame"], "track": job["track"], "bin": job["bin"],
               "camera_nest": job["camera_nest"], "span_end": max(s["nest_last"] for s in doc["spans"]) + 1,
               "expect_v1": doc["expect_v1"], "placements": doc["placements"], "markers": markers}
    print(json.dumps(ping(), ensure_ascii=False))
    shutil.copy2(job["from_prproj"], prproj)
    try:
        r = call(BUILD_JSX % json.dumps(payload, ensure_ascii=False), timeout=900)
    except BridgeError as e:
        # The script threw: its finally closed the copy unsaved, so no half-built project is left to open. A
        # timeout is different: the call still runs once Premiere is free and may yet save, so the copy stays.
        if str(e).startswith("ExtendScript error") and prproj.exists():
            prproj.unlink()
        else:
            print(f"{prproj} left in place: the call may still be running in Premiere; ping, then check it",
                  file=sys.stderr)
        raise
    (out / "build_result.json").write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(r, indent=1, ensure_ascii=False))
    return r


def export(job):
    out = Path(job["out"])
    prproj = (out / Path(job["from_prproj"]).name).resolve()
    if not prproj.is_file():
        raise SystemExit(f"no built project at {prproj}")
    target = (out / job["export"]["file"]).resolve()
    if target.exists():
        raise SystemExit(f"{target} exists")
    preset = Path(job["export"]["preset"]).resolve()
    if not preset.is_file():
        raise SystemExit(f"no preset {preset}")
    import time
    from pipeline.edit.ppro.exports import Seq, pending_frames
    print(json.dumps(ping(), ensure_ascii=False))
    # Exporting the moment the project opens rendered Premiere's Media pending card over the recording (S3's
    # final_r5, 2026-10-27: 618 s of 640, then 18 s on a second open); so open, give Premiere time to load the
    # media, and export again in the same open project while the card shows
    tries = []
    try:                                               # the open too: a dialog on open must still end in a close
        call(OPEN_JSX % json.dumps(str(prproj)), timeout=600)
        time.sleep(job["export"].get("settle_s", SETTLE_S))
        for k in range(max(1, job["export"].get("tries", TRIES))):
            target.unlink(missing_ok=True)
            r = call(EXPORT_JSX % json.dumps({"prproj": str(prproj), "sequence": job["final_sequence"],
                                              "fps": job["fps"], "target": str(target), "preset": str(preset)}),
                     timeout=4 * 3600)
            if not target.exists():
                raise SystemExit(f"Premiere exported nothing ({r})")
            n = frame_count(target)
            r.update({"file": str(target), "file_frames": n, "try": k + 1})
            r["pending_card_at_s"] = pending_frames(Seq({"name": job["final_sequence"], "fps": job["fps"],
                                                         "frames": n, "dir": str(out), "h264": {"path": str(target)}}))
            tries.append({"try": k + 1, "frames": n, "pending_s": len(r["pending_card_at_s"])})
            print(json.dumps(tries[-1]), flush=True)
            if n != r["frames"] or not r["pending_card_at_s"]:
                break
    finally:
        call(CLOSE_JSX % json.dumps(str(prproj)), timeout=300)
    r["tries"] = tries
    (out / "export_result.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(json.dumps(r, indent=1))
    if n != r["frames"] or r["pending_card_at_s"]:
        raise SystemExit("the export isn't whole: frames or Premiere's Media pending card (export again)")
    return r


# ---------------------------------------------------------------------------------------------------------- verify

def camera(xml, nest):
    """The camera nest's Basic Motion keyframes from the approved XML: (when, scale %), (when, cx, cy), where Center
    is (where the clip's centre lands - frame / 2) / frame size (pipeline.edit.premiere's convention)."""
    root = ET.parse(xml).getroot()
    seq = [s for s in root.iter("sequence") if s.findtext("name") == nest]
    if len(seq) != 1:
        raise SystemExit(f"{xml}: {len(seq)} sequences named {nest!r}")
    clips = seq[0].find("media/video/track").findall("clipitem")
    if len(clips) != 1 or (clips[0].findtext("start"), clips[0].findtext("in")) != ("0", "0"):
        raise SystemExit(f"{nest}: V1 isn't one clip at 0 from 0")
    clip = clips[0]
    sc, ce = [], []
    for f in clip.iter("filter"):
        if f.find("effect").findtext("name") != "Basic Motion":
            continue
        for p in f.find("effect").findall("parameter"):
            ks = p.findall("keyframe")
            if p.findtext("name") == "Scale":
                sc = [(int(k.findtext("when")), float(k.findtext("value"))) for k in ks] or \
                     [(0, float(p.findtext("value")))]
            if p.findtext("name") == "Center":
                ce = [(int(k.findtext("when")), float(k.find("value").findtext("horiz")),
                       float(k.find("value").findtext("vert"))) for k in ks] or [(0, 0.0, 0.0)]
    return sc, ce


def box_at(cam, k, box, W, H):
    """box (source px) where the camera puts it at nest frame k, linear between keyframes (premiere.py's)."""
    import numpy as np
    sc, ce = cam
    s = float(np.interp(k, [w for w, _ in sc], [v for _, v in sc])) / 100
    cx = float(np.interp(k, [w for w, *_ in ce], [c[1] for c in ce])) * W
    cy = float(np.interp(k, [w for w, *_ in ce], [c[2] for c in ce])) * H
    x0, y0, x1, y1 = box
    return (W / 2 + cx + (x0 - W / 2) * s, H / 2 + cy + (y0 - H / 2) * s,
            W / 2 + cx + (x1 - W / 2) * s, H / 2 + cy + (y1 - H / 2) * s)


def _gray(mp4, W, H):
    import subprocess
    import numpy as np
    from pipeline.config import tool
    p = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-nostdin", "-i", str(mp4), "-an", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    n = W * H
    try:
        while True:
            buf = p.stdout.read(n)
            if len(buf) < n:
                break
            yield np.frombuffer(buf, np.uint8).reshape(H, W)
    finally:
        p.kill()
        p.wait()


def _pcm(mp4):
    import subprocess
    import numpy as np
    from pipeline.config import tool
    out = subprocess.run([tool("ffmpeg"), "-v", "error", "-nostdin", "-i", str(mp4), "-vn", "-f", "f32le", "-ac", "2",
                          "-ar", "48000", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).reshape(-1, 2)


def _loudness(mp4):
    import re
    import subprocess
    from pipeline.config import tool
    err = subprocess.run([tool("ffmpeg"), "-v", "info", "-nostdin", "-i", str(mp4), "-vn", "-af", "ebur128=peak=true",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    tail = err[err.rfind("Summary:"):]
    get = lambda pat: float(re.search(pat, tail).group(1))
    return {"integrated_lufs": get(r"I:\s+(-?[\d.]+) LUFS"), "lra_lu": get(r"LRA:\s+(-?[\d.]+) LU"),
            "true_peak_dbfs": get(r"Peak:\s+(-?[\d.]+) dBFS")}


def verify(job):
    """The new export against the one David uploaded: same length, the same sound, the same picture outside the
    blur's box (where the camera puts it, with a margin for the encoder's blocks), and the box unreadable on every
    frame of the span (Windows OCR and RapidOCR on 2x crops, the reference's crops read as the control)."""
    import numpy as np
    from PIL import Image
    from pipeline.edit import linecheck
    from pipeline.edit.ppro.exports import Seq
    out, fps, W, H, v = Path(job["out"]), job["fps"], job["width"], job["height"], job["verify"]
    new, ref = out / job["export"]["file"], Path(v["reference"])
    doc = json.loads((out / PLAN).read_text(encoding="utf-8"))
    at = job["nest_at_frame"]
    cam = camera(job["approved_xml"], job["camera_nest"])
    blur = {s["id"]: s for s in doc["spans"]}
    spans = [(blur[b["id"]]["nest_first"] + at, blur[b["id"]]["nest_last"] + at, b["box"], b["id"])
             for b in job["blurs"]]
    res = {"new": str(new), "reference": str(ref)}
    n_new, n_ref = frame_count(new), frame_count(ref)
    res["frames"] = {"new": n_new, "reference": n_ref, "same": n_new == n_ref}

    # the sound: sample for sample, and its loudness
    a, b = _pcm(new), _pcm(ref)
    res["audio"] = {"samples": [len(a), len(b)], "max_abs_diff": float(np.abs(a - b).max()) if len(a) == len(b) else None,
                    "new": _loudness(new), "reference": _loudness(ref)}
    del a, b

    # the picture, every frame (luma): outside the box, and inside it
    M = 16                                             # H.264 works in 16 px blocks: a change reaches that far
    def region(k):
        """Every blur box on frame k (several blurs can share a frame), as one mask, or None."""
        hit = [box_at(cam, k - at, box, W, H) for f0, f1, box, _ in spans if f0 <= k <= f1]
        if not hit:
            return None
        m = np.zeros((H, W), bool)
        for x0, y0, x1, y1 in hit:
            m[max(0, int(y0) - M):min(H, int(math.ceil(y1)) + M), max(0, int(x0) - M):min(W, int(math.ceil(x1)) + M)] = True
        return m
    rows = []
    for k, (fa, fb) in enumerate(zip(_gray(new, W, H), _gray(ref, W, H))):
        d = np.abs(fa.astype(np.int16) - fb.astype(np.int16))
        m = region(k)
        if m is not None:
            inside, outside = d[m], d[~m]
            rows.append((k, float(outside.mean()), int(outside.max(initial=0)), int((outside > 16).sum()),
                         float(inside.mean())))
        else:
            rows.append((k, float(d.mean()), int(d.max()), int((d > 16).sum()), None))
    res["picture_frames_compared"] = len(rows)
    near = lambda k: any(f0 - 90 <= k <= f1 + 90 for f0, f1, *_ in spans)
    inspan = [r for r in rows if r[4] is not None]
    far = [r for r in rows if not near(r[0])]
    edge = [r for r in rows if near(r[0]) and r[4] is None]
    stat = lambda rs, i: {"mean": round(float(np.mean([r[i] for r in rs])), 4) if rs else None,
                          "max": round(float(np.max([r[i] for r in rs])), 4) if rs else None}
    res["picture"] = {
        "away_from_blur": {"frames": len(far), "mean_abs_diff": stat(far, 1), "max_abs_diff": stat(far, 2),
                           "pixels_over_16": stat(far, 3)},
        "within_3_s_of_blur_outside_it": {"frames": len(edge), "mean_abs_diff": stat(edge, 1),
                                          "max_abs_diff": stat(edge, 2), "pixels_over_16": stat(edge, 3)},
        "blur_span_outside_box": {"frames": len(inspan), "mean_abs_diff": stat(inspan, 1),
                                  "max_abs_diff": stat(inspan, 2), "pixels_over_16": stat(inspan, 3)},
        "blur_span_inside_box": {"mean_abs_diff": stat(inspan, 4)},
        "worst_frames": sorted(([r[0], tc(r[0], fps), round(r[1], 3), r[2], r[3]] for r in rows),
                               key=lambda x: -x[3])[:8]}
    chk = out / "checks"
    chk.mkdir(exist_ok=True)
    np.save(chk / "picture_diff.npy", np.array([(r[0], r[1], r[2], r[3], -1 if r[4] is None else r[4])
                                                for r in rows], np.float64))   # frame, mean, max, >16, inside

    # readability: every frame of each span (and two either side), cropped where the camera puts the box, 2x; the
    # box's mean difference from the reference at each end (blurred or not). The reference's crops are the OCR
    # control: every 10th frame, or every frame of a span under 60 frames (a short fix may leave only a few
    # readable frames in the reference)
    crops_new, crops_ref = chk / "ocr_new", chk / "ocr_ref"
    for d in (crops_new, crops_ref):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    sn = Seq({"name": "new", "fps": fps, "frames": n_new, "dir": str(out), "h264": {"path": str(new)}})
    sr = Seq({"name": "ref", "fps": fps, "frames": n_ref, "dir": str(out), "h264": {"path": str(ref)}})
    for f0, f1, box, bid in spans:
        lo, hi = f0 - 2, f1 + 2
        edges = {}
        for (k, _, fa), (_, _, fb) in zip(sn.scan(start=lo / fps, end=hi / fps), sr.scan(start=lo / fps, end=hi / fps)):
            x0, y0, x1, y1 = box_at(cam, min(max(k, f0), f1) - at, box, W, H)
            c = (max(0, int(x0) - 8), max(0, int(y0) - 8), min(W, int(math.ceil(x1)) + 8), min(H, int(math.ceil(y1)) + 8))
            ca, cb = fa[c[1]:c[3], c[0]:c[2]], fb[c[1]:c[3], c[0]:c[2]]
            edges[k] = round(float(np.abs(ca.astype(np.int16) - cb.astype(np.int16)).mean()), 3)
            big = lambda arr: Image.fromarray(arr).resize((arr.shape[1] * 2, arr.shape[0] * 2), Image.LANCZOS)
            big(ca).save(crops_new / f"{k:06d}_{bid}.png")
            if (k - lo) % 10 == 0 or hi - lo < 60:
                big(cb).save(crops_ref / f"{k:06d}_{bid}.png")
        res.setdefault("edges", {}).update(
            {f"{bid} {tc(k, fps)} ({'in' if f0 <= k <= f1 else 'outside'} the blur)": edges[k]
             for k in (lo, lo + 1, f0, f0 + 1, f0 + 2, f1 - 2, f1 - 1, f1, f1 + 1, f1 + 2) if k in edges})
    words = [w.lower().replace("-", "").replace("_", "") for w in v["private_words"]]
    hit = lambda text: [w for w in words if w in text.lower().replace("-", "").replace("_", "").replace(" ", "")]
    win_new, win_ref = linecheck.ocr(crops_new), linecheck.ocr(crops_ref)
    read_new = {f: " ".join(w[0] for w in ws) for f, ws in win_new.items() if ws}
    read_ref = {f: " ".join(w[0] for w in ws) for f, ws in win_ref.items() if ws}
    res["ocr_windows"] = {
        "new_crops": len(list(crops_new.glob("*.png"))), "new_with_any_text": len(read_new),
        "new_private_hits": {f: t for f, t in read_new.items() if hit(t)},
        "new_text_sample": dict(list(read_new.items())[:10]),
        "reference_crops": len(list(crops_ref.glob("*.png"))),
        "reference_private_hits": sum(1 for t in read_ref.values() if hit(t)),
        "reference_text_sample": dict(list(read_ref.items())[:3])}
    try:
        from pipeline.ml import ocr as ml_ocr
        rr = ml_ocr.read(sorted(crops_new.glob("*.png")), model="medium", device="cuda")
        rf = ml_ocr.read(sorted(crops_ref.glob("*.png")), model="medium", device="cuda")
        txt = lambda rec: " ".join(ln.get("text", "") for ln in rec.get("lines", []))
        said = {Path(x["path"]).name: txt(x) for x in rr if txt(x).strip()}
        res["ocr_rapid"] = {
            "new_crops": len(rr), "new_with_any_text": len(said),
            "new_private_hits": {f: t for f, t in said.items() if hit(t)},
            "new_text_sample": dict(list(said.items())[:10]),
            "reference_crops": len(rf), "reference_private_hits": sum(1 for x in rf if hit(txt(x))),
            "reference_text_sample": dict(list({Path(x["path"]).name: txt(x) for x in rf}.items())[:3])}
    except Exception as e:                             # the second reader is a bonus, never the gate
        res["ocr_rapid"] = {"error": str(e)[:300]}
    # the verdict: every check must be able to fail
    rec_of = {pl["start"] + at + i: pl["src_first"] + i for pl in doc["placements"] for i in range(pl["end"] - pl["start"])}
    shown = [r for r in inspan if v["visible_first"] <= rec_of.get(r[0], -1) <= v["visible_last"]]
    # a blur shows as a difference inside the box well above the same frame's difference outside it (the encoder's
    # noise there); a missing or switched-off blur leaves the two alike
    ratio = [r[4] / max(r[1], 0.01) for r in shown]
    res["picture"]["inside_box_while_the_pane_shows"] = {
        "frames": len(shown), "min_mean_abs_diff": round(min(r[4] for r in shown), 3) if shown else None,
        "min_inside_over_outside": round(min(ratio), 1) if ratio else None,
        "weakest_frame": tc(shown[ratio.index(min(ratio))][0], fps) if ratio else None}
    # the encoder's noise: frames away from the blur (all, and typical), and the 3 s either side of it
    floor = round(float(np.percentile([r[1] for r in far], 99)), 4) if far else 0.0
    near_floor = max([r[1] for r in edge], default=0.0)
    res["picture"]["noise_floor"] = {"away_p99_mean_abs_diff": floor,
                                     "away_median_mean_abs_diff": round(float(np.median([r[1] for r in far])), 4)
                                     if far else None, "near_max_mean_abs_diff": round(near_floor, 4)}
    pic, au, wo = res["picture"], res["audio"], res["ocr_windows"]
    failed = []
    if not res["frames"]["same"] or res["picture_frames_compared"] != n_ref:
        failed.append("lengths differ, or not every frame was compared")
    if au["samples"][0] != au["samples"][1]:
        failed.append("audio lengths differ")
    if (abs(au["new"]["integrated_lufs"] - au["reference"]["integrated_lufs"]) > 0.1
            or abs(au["new"]["true_peak_dbfs"] - au["reference"]["true_peak_dbfs"]) > 0.1):
        failed.append("loudness or true peak changed by more than 0.1")
    if inspan and pic["blur_span_outside_box"]["mean_abs_diff"]["max"] > 2 * max(near_floor, floor) + 0.05:
        failed.append("outside the box during the blur, a frame differs more than the frames around it do")
    if inspan and pic["blur_span_outside_box"]["pixels_over_16"]["max"] > max(
            [r[3] for r in edge], default=0) + 50:
        failed.append("outside the box during the blur, more pixels change by over 16 levels than around it")
    if not shown or pic["inside_box_while_the_pane_shows"]["min_inside_over_outside"] < 5:
        failed.append("a frame showing the pane has no blur in the box (or no such frame was found)")
    if wo["reference_crops"] == 0 or wo["reference_private_hits"] == 0:
        failed.append("Windows OCR read nothing private on the reference: the OCR control failed, so no OCR verdict")
    if wo["new_private_hits"]:
        failed.append(f"Windows OCR read private text in {len(wo['new_private_hits'])} blurred frame(s)")
    if res["ocr_rapid"].get("new_private_hits"):
        failed.append(f"RapidOCR read private text in {len(res['ocr_rapid']['new_private_hits'])} blurred frame(s)")
    res["verdict"] = {"pass": not failed, "failed": failed}
    (chk / "verify.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))
    if failed:
        raise SystemExit("verify failed: " + "; ".join(failed))
    return res


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2 or argv[0] not in ("plan", "build", "export", "verify"):
        print(__doc__)
        return 2
    job = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    {"plan": plan, "build": build, "export": export, "verify": verify}[argv[0]](job)
    return 0


if __name__ == "__main__":
    sys.exit(main())
