"""The logo outro's media (R96, R204) for a stage review or a Quick Series final, with or without an earlier final.

    python -m pipeline.edit.ppro.logo runs/<run_id> [--dry]

media(run_dir, plan): the logo file of the newest final_r*/final_report.json (by when it was built) whose logo can
be taken as it is (its media.logo, as final_quick.logo_media took it). The glob takes pipeline.edit.final_remotion's
final_remotion_r* folders too: its plan (final_quick.plan_final) writes the same report. A final is passed over when
its logo was made from other settings or by an older premiere.logo_outro (premiere.LOGO_OUTRO_VERSION; R321's fade
is version 2), when the file is gone (pruned: it is made again), or when its raise is off this plan's target by more
than final.LOGO_MATCH_DB; so a new round gets the current logo while the old finals keep theirs untouched (Section
A's archived finals name version 1's). With none, the logo is made as final.prepare makes it: the plan's logo_outro
settings, else the dashboard exercise's (final.LOGO_FROM; R96: David's "Outro" sequence, LogoAnimation.mp4 fading in
over the Rossini), rendered once by premiere.logo_outro into the run's graphics/; then its music raised to where the approved sequence's narration plays in Premiere's mix (the plan's
voice_lufs_after plus final.PREMIERE_MONO_DB) through the voice's limiter, in up to final.LOGO_PASSES passes to within
final.LOGO_MATCH_DB of that (final.logo_at, R204), its true peak at final.MIX_MAX_PEAK_DBTP or under. Each is a new
file beside the last (an open project locks the one it uses), reused when it exists. No Premiere: the level as
Premiere plays it is the final's mix check.

media_info() says where the file came from and, for a made one, its measures and the finals it passed over; dry=True
makes nothing and returns what it would take or make. For an archived run (pipeline.config.run_dir: G:), a non-dry
call makes the current logo in the archive's own graphics/, beside the old files and overwriting none (logo_outro
and final.with_audio reuse what exists): a new stage or final of an archived run (pipeline.edit.stage) is a
deliberate act.
"""
import argparse
import json
import re
import sys
from pathlib import Path

from pipeline.config import EXERCISES, run_path
from pipeline.edit import loudness as ldn


def finals(run_dir):
    """The run's final_r*/final_report.json naming a logo, oldest first: by when the report was written (a final writes
    it when it is built, and nothing rewrites it), the round's number breaking a tie (an archive's 2 s times). The
    Premiere (final_r*) and Remotion (final_remotion_r*) rounds count separately, so their numbers alone don't order
    them (Fable's L1)."""
    def logo_of(p):
        return (json.loads(p.read_text(encoding="utf-8")).get("media") or {}).get("logo")
    return sorted((p for p in Path(run_dir).glob("final_r*/final_report.json") if logo_of(p)),
                  key=lambda q: (q.stat().st_mtime, int(re.sub(r"\D", "", q.parent.name) or 0)))


def settings(plan):
    """The logo outro's settings (R96) and where they came from, as final.prepare reads them."""
    from pipeline.edit.ppro import final
    lg = plan["settings"].get("logo_outro")
    if lg:
        return lg, "the plan's settings (the exercise's edit_settings.json logo_outro)"
    path = EXERCISES / final.LOGO_FROM / "edit_settings.json"
    return json.loads(path.read_text(encoding="utf-8"))["logo_outro"], str(path)


def rendered_path(run_dir, lg, fps, W, H):
    """Where premiere.logo_outro puts the logo for these settings (premiere.logo_outro_path, its own naming)."""
    from pipeline.edit import premiere as pr
    return pr.logo_outro_path(run_dir, lg, fps, W, H)


def logo_named(report):
    """The logo file a final's report names, as recorded (D: for an archived run)."""
    return json.loads(Path(report).read_text(encoding="utf-8"))["media"]["logo"]


def is_render_of(logo, render):
    """True when logo is the render itself or its R204 raise (final.logo_at: <render stem>.ld<hash>.mp4)."""
    name = Path(logo).name
    return name == render.name or name.startswith(render.stem + ".")


def reusable(run_dir, plan, target=None, why=None):
    """The newest final whose logo can be taken as it is, or None: the current settings' render or its R204 raise
    (rendered_path, is_render_of), still on disk (Fable's L3), and, given target (LUFS), raised to within
    final.LOGO_MATCH_DB of it, measured (L2: a raise made for another plan's loudness is made again; 1 to 2 s). why, a
    dict, gets each final passed over and the reason."""
    from pipeline.edit.ppro import final
    lg, _ = settings(plan)
    want = rendered_path(run_dir, lg, plan["fps"], plan["width"], plan["height"])
    why = {} if why is None else why
    for p in reversed(finals(run_dir)):
        named = logo_named(p)
        logo, name = run_path(named), Path(named).name
        if not is_render_of(named, want):
            why[p.parent.name] = f"{name}: another render (other settings, or an older premiere.logo_outro)"
        elif not logo.exists():
            why[p.parent.name] = f"{name}: missing (pruned?), made again"
        elif target is not None and abs((lufs := ldn.measure([logo])[0]) - target) > final.LOGO_MATCH_DB + 1e-6:
            why[p.parent.name] = f"{name}: raised to {lufs} LUFS, this plan's target is {target}"
        else:
            return p
    return None


def media_info(run_dir, plan, dry=False):
    """{"logo": the file, "from": the final it came from or "made", ...}; the module's docstring."""
    from pipeline.edit import premiere as pr
    from pipeline.edit.ppro import final
    run_dir = Path(run_dir).resolve()
    ld, lk = plan["settings"]["loudness"], plan["loudness"]
    target = round(lk["voice_lufs_after"] + final.PREMIERE_MONO_DB, 2)     # the narration as Premiere plays it
    older = {}                                            # the finals passed over, and why: theirs stay as they are
    got = reusable(run_dir, plan, target, older)
    if got:                                               # the recorded path where it is now (an archived run: G:)
        return {"logo": str(run_path(logo_named(got))), "from": got.parent.name, "report": str(got)}
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    lg, where = settings(plan)
    if dry:
        src = rendered_path(run_dir, lg, fps, W, H)
        inputs = [lg["video"]["path"]] + [m["path"] for m in lg["music"]]
        return {"logo": None, "from": "made (dry: nothing made)", "settings": where, "passed_over": older,
                "inputs": {p: Path(p).exists() for p in inputs},
                "render": {"file": str(src), "exists": src.exists(), "by": "pipeline.edit.premiere.logo_outro",
                           "length_s": lg["length_s"], "size": [W, H], "fps": fps,
                           "video": {k: lg["video"][k] for k in ("at_s", "fade_in_s")},
                           "music": [{k: m[k] for k in ("level", "fade_out")}
                                     | {"fade_rendered": list(pr.logo_fade(m["fade_out"], lg["length_s"])),
                                        "fade_power": pr.LOGO_FADE_POWER} for m in lg["music"]],
                           "version": pr.LOGO_OUTRO_VERSION},
                "raise": {"by": "pipeline.edit.ppro.final.logo_at (R204)", "target_lufs": target,
                          "within_lu": final.LOGO_MATCH_DB, "passes": final.LOGO_PASSES,
                          "limit_dbfs": ld["limit_dbfs"], "max_true_peak_dbtp": final.MIX_MAX_PEAK_DBTP,
                          "file": f"{src.stem}.ld<hash>.mp4 beside it"}}
    missing = [p for p in [lg["video"]["path"]] + [m["path"] for m in lg["music"]] if not Path(p).exists()]
    if missing:
        raise SystemExit(f"the logo outro's sources are missing: {missing}")
    if older:
        print(f"the logo outro is made for this round; finals passed over: {json.dumps(older)}")
    src = pr.logo_outro(run_dir, {**plan, "settings": {**plan["settings"], "logo_outro": lg}}, fps, W, H)
    logo, sound = final.logo_at(src, target, ld)
    if sound["true_peak_dbtp"] > final.MIX_MAX_PEAK_DBTP:
        raise SystemExit(f"the logo's music peaks at {sound['true_peak_dbtp']} dBTP after its limiter")
    return {"logo": str(logo), "from": "made", "settings": where, "passed_over": older, "render": str(src),
            "target_lufs": target, "sound": sound}


def media(run_dir, plan):
    """The logo outro's file (the module's docstring)."""
    return Path(media_info(run_dir, plan)["logo"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run_dir")
    ap.add_argument("--dry", action="store_true", help="make nothing: say what would be taken or made")
    a = ap.parse_args(argv)
    run_dir = Path(a.run_dir).resolve()
    plan = json.loads((run_dir / "edit_plan.json").read_text(encoding="utf-8"))
    print(json.dumps(media_info(run_dir, plan, dry=a.dry), indent=1))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
