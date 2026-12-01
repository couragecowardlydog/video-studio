"""Flag footage frames with text-like edge patterns for manual review; no OCR or AI is used.

    python -m shorts.footage_audit runs/<run_id>
"""
import argparse
import json
import os
import subprocess
from io import BytesIO

from PIL import Image, ImageFilter

from .core import FPS


def frame_has_text_like_edges(image):
    """Heuristic only: find short horizontal groups of sparse edges that resemble text rows."""
    gray = image.convert("L")
    gray.thumbnail((320, 570))
    edges = gray.filter(ImageFilter.FIND_EDGES)
    width, height = edges.size
    px = edges.load()
    threshold = max(3, round(width * 0.012))
    active = []
    for y in range(height):
        count = sum(1 for x in range(width) if px[x, y] >= 70)
        active.append(threshold <= count <= width * 0.45)

    groups, start, last = [], None, None
    for y, is_active in enumerate(active + [False]):
        if is_active:
            if start is None:
                start = y
            last = y
        elif start is not None:
            if 3 <= last - start + 1 <= 32:
                groups.append((start, last))
            start = last = None

    columns = [False] * width
    for y0, y1 in groups:
        for y in range(y0, y1 + 1):
            for x in range(width):
                if px[x, y] >= 70:
                    columns[x] = True
        span = sum(columns)
        if span >= max(24, round(width * 0.08)) and span <= width * 0.98:
            return True
        columns = [False] * width
    return False


def _sample_frame(path, at):
    try:
        result = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", f"{at:.3f}", "-i", path, "-frames:v", "1",
             "-vf", "scale=320:-1", "-f", "image2pipe", "-vcodec", "png", "-"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    except subprocess.CalledProcessError as error:
        details = error.stderr.decode(errors="replace").strip()
        raise RuntimeError(f"Could not sample footage {path!r} at {at:.2f}s: {details}") from error
    if not result.stdout:
        raise RuntimeError(f"No frame returned from footage {path!r} at {at:.2f}s")
    return Image.open(BytesIO(result.stdout)).convert("RGB")


def audit_timeline(timeline):
    """Return unique source-frame candidates; callers decide how to present manual review."""
    seen, report = set(), []
    for beat in timeline:
        for shot in beat.get("shots", []):
            path = shot.get("clip")
            if not path:
                continue
            if not os.path.isfile(path):
                raise FileNotFoundError(f"Footage clip does not exist: {path}")
            at = max(0.0, float(shot.get("in", 0)) +
                     float(shot.get("frames", 0)) / FPS * float(shot.get("speed", 1.0)) / 2)
            key = (path, round(at, 2))
            if key in seen:
                continue
            seen.add(key)
            candidate = frame_has_text_like_edges(_sample_frame(path, at))
            report.append({"clip": path, "query": shot.get("query", ""), "at_second": round(at, 2),
                           "text_like_edges": candidate, "review": "manual" if candidate else "not_flagged"})
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dir")
    run_dir = os.path.abspath(parser.parse_args().run_dir)
    timeline_path = os.path.join(run_dir, "build", "timeline.json")
    with open(timeline_path, encoding="utf-8") as file:
        timeline = json.load(file)
    report = audit_timeline(timeline)
    candidates = [row for row in report if row["text_like_edges"]]
    print(f"Checked {len(report)} unique source frames; {len(candidates)} need manual review.")
    for row in candidates:
        print(f"Review {row['clip']} at {row['at_second']:.2f}s (query: {row['query']})")


if __name__ == "__main__":
    main()
