"""Re-render a finished run's graphics with the current design system; no AI or network calls.

    python -m shorts.redesign runs/<run_id>

Reuses the run's footage (build/video.mp4), timeline and mixed audio; only the graphics layer is redrawn.
Writes video_redesign.mp4 and contact_redesign.jpg next to the original, and prints a design audit.
"""
import argparse
import json
import os
import subprocess
import sys

from . import theme

theme.from_argv(sys.argv[1:])

from . import compose, output, story as story_mod  # noqa: E402
from .core import FPS, H, W, log, probe_duration, run  # noqa: E402
from .graphics.audit import audit, frame_difference  # noqa: E402
from PIL import Image  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run_dir")
    run_dir = os.path.abspath(p.parse_args().run_dir)
    build = os.path.join(run_dir, "build")
    story = story_mod.load(os.path.join(run_dir, "story.json"))
    timeline = json.load(open(os.path.join(build, "timeline.json"), encoding="utf-8"))
    footage = os.path.join(build, "video.mp4")
    total = timeline[-1]["start"] + timeline[-1]["frames"]
    if abs(probe_duration(footage) * FPS - total) > 2:
        raise SystemExit("build/video.mp4 no longer matches build/timeline.json; re-run the pipeline instead")

    graphics, _, _ = compose.build_graphics(story, timeline, {})
    for i, msg in audit(graphics, timeline, story["beats"]):
        log(f"  audit: beat {i} ({story['beats'][i]['kind']}): {msg}")

    silent = os.path.join(build, "graphics_redesign.mp4")
    compose.render(footage, story, timeline, total, silent, build, graphics)
    out = os.path.join(run_dir, "video_redesign.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", os.path.join(run_dir, "video.mp4"),
         "-map", "0:v", "-map", "1:a", "-c", "copy", "-shortest", "-movflags", "+faststart", out])
    if story.get("loop"):
        first = _boundary_frame(out)
        last = _boundary_frame(out, last=True)
        log(f"  loop: mean first/last frame RGB difference {frame_difference(first, last):.1f}/255")
    output.contact_sheet(out, timeline, os.path.join(run_dir, "contact_redesign.jpg"))
    log(f"Done: {out} ({probe_duration(out):.2f}s)")


def _boundary_frame(path, last=False):
    position = ["-sseof", "-0.05"] if last else []
    try:
        result = subprocess.run(
            ["ffmpeg", "-v", "error", *position, "-i", path, "-frames:v", "1",
             "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"Could not inspect loop boundary frame: {error.stderr.decode(errors='replace')}") from error
    expected = W * H * 3
    if len(result.stdout) != expected:
        raise SystemExit(f"Could not inspect loop boundary frame: expected {expected} bytes, got {len(result.stdout)}")
    return Image.frombytes("RGB", (W, H), result.stdout)


if __name__ == "__main__":
    main()
