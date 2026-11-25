"""Command line entry point: python -m shorts stories/<story>.json"""
import argparse
import json
import os
import sys

from . import compose, footage, narration, output, sound, story as story_mod, timeline as timeline_mod
from .core import FPS, ROOT, env, load_env, log, probe_duration
from .providers import market


def load_data(story):
    data, sources = {}, []
    for name, cfg in story.get("data", {}).items():
        if cfg.get("provider", "yahoo") != "yahoo":
            raise SystemExit(f"data.{name}: unknown provider {cfg.get('provider')}")
        data[name] = market.series(cfg["symbol"], os.path.join(ROOT, "media", "market"), cfg.get("range", "1y"), log)
        sources.append(f"{cfg['symbol']} daily closes: Yahoo Finance ({data[name][0][0]} to {data[name][-1][0]})")
    return data, sources


def narrate(story, build):
    cfg = story["narration"]
    lines = [b["vo"] for b in story["beats"]]
    deliveries = [b.get("delivery") for b in story["beats"]]
    if cfg.get("file"):
        path = os.path.join(ROOT, cfg["file"])
    else:
        path = narration.synthesize(lines, cfg, build, deliveries)
    
    # Keep trying to align and repair until successful or max attempts
    max_repairs = 5
    attempts = 0
    last_error = None
    while attempts < max_repairs:
        try:
            vo = narration.align(path, lines, build)
            break
        except narration.IncompleteNarration as error:
            if cfg.get("file"):
                raise
            attempts += 1
            last_error = error
            if attempts >= max_repairs:
                log(f"    ! Too many alignment failures (>{max_repairs}), skipping narration")
                return None, None
            path = narration.repair_line(path, lines, cfg, build, error, deliveries)
        except SystemExit as e:
            # Catch other narration errors like pause edit failures
            log(f"    ! Narration error: {e}; skipping narration")
            return None, None
    
    try:
        pause_before = {b["index"]: float(b["pause_before"]) for b in story["beats"] if "pause_before" in b}
        path, vo = narration.edit_pauses(path, vo, cfg["max_pause"], pause_before, build)
    except SystemExit as e:
        log(f"    ! Pause edit failed: {e}; using unedited narration")
        # Use the narration without pause editing - vo already has alignment
        vo["removed"] = 0
        vo["added"] = 0
    
    json.dump({"audio": path, **vo}, open(os.path.join(build, "alignment.json"), "w"), indent=1)
    log(f"    alignment: {vo['matched_words']}/{vo['total_words']} words matched; "
        "estimated timings are marked in alignment.json")
    log(f"    pause edit: -{vo.get('removed', 0):.2f}s dead air, +{vo.get('added', 0):.2f}s deliberate pauses")
    for t, line in zip(vo["onsets"], lines):
        log(f"    {t:6.2f}s  {line}")
    return path, vo


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("story")
    p.add_argument("--out-dir", default=os.path.join(ROOT, "output"))
    p.add_argument("--allow-silent", action="store_true",
                   help="render without narration if it fails (default: abort instead of shipping a silent video)")
    args = p.parse_args()

    load_env()
    story = story_mod.load(args.story)
    name = os.path.splitext(os.path.basename(args.story))[0]
    build = os.path.join(ROOT, "build", name)
    analysis = os.path.join(ROOT, "build", "analysis")
    for d in (build, analysis, args.out_dir):
        os.makedirs(d, exist_ok=True)

    vo, vo_path = None, None
    if story.get("narration"):
        log("1/7 Narration")
        vo_path, vo = narrate(story, build)
        if vo is None and not args.allow_silent:
            sys.exit("Narration failed; refusing to render a video without its voice-over "
                     "(pass --allow-silent to override).")
    data, data_sources = load_data(story)

    timeline, total = timeline_mod.build(story["beats"], vo, story)
    log(f"2/7 Timeline: {len(timeline)} beats, {sum(len(t['shots']) for t in timeline)} shots, {total / FPS:.1f}s")
    log("3/7 Footage (Pexels) + cut points")
    footage.select(story, timeline, env("PEXELS_API_KEY"), analysis)
    json.dump(timeline, open(os.path.join(build, "timeline.json"), "w"), indent=1)
    log("4/7 Rendering shots")
    video = footage.render(timeline, story, build)

    log("5/7 Graphics + captions + grain")
    graphics, events, lower_thirds_info = compose.build_graphics(story, timeline, data)
    out = os.path.join(args.out_dir, f"{name}.mp4")
    sounds = []
    if vo:
        silent = os.path.join(build, "graphics.mp4")
        compose.render(video, story, timeline, total, silent, build, graphics)
        log("6/7 Sound design + mix")
        music, ambience, sfx, silence_moments = sound.plan(story, timeline, events, vo)
        log(f"    narration{' + music' if music else ''} + {len(ambience)} ambience + {len(sfx)} sfx")
        sound.mix(silent, vo_path, total, out, music, ambience, sfx, silence_moments, loop=bool(story.get("loop")))
        used = ([music] if music else []) + [a[0] for a in ambience] + [s for s, _ in sfx]
        sounds = list({x["id"]: x for x in used}.values())
    else:
        compose.render(video, story, timeline, total, out, build, graphics)
    log("7/7 Contact sheet + credits")
    output.preview(out, os.path.join(args.out_dir, f"{name}_preview.mp4"))
    output.contact_sheet(out, timeline, os.path.join(args.out_dir, f"{name}_contact.jpg"))
    output.credits(story, timeline, os.path.join(args.out_dir, f"{name}_credits.txt"), sounds, data_sources)
    log(f"\nDone: {out} ({probe_duration(out):.2f}s)")
