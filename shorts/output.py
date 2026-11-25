"""Deliverables next to the video: preview copy, contact sheet and credits."""
from .core import run


def preview(final, out):
    # VS Code's player cannot decode AAC and plays silently; Opus audio works there.
    run(["ffmpeg", "-y", "-v", "error", "-i", final, "-c:v", "copy", "-c:a", "libopus", "-b:a", "160k", out])


def contact_sheet(final, timeline, out):
    picks = [tl["start"] + int(tl["frames"] * 0.8) for tl in timeline]
    sel = "+".join(f"eq(n\\,{f})" for f in picks)
    cols = min(6, len(picks))
    rows = -(-len(picks) // cols)
    run(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf",
         f"select='{sel}',scale=300:-2,tile={cols}x{rows}:padding=8:color=white",
         "-frames:v", "1", "-update", "1", out])


def credits(story, timeline, path, sounds=(), data_sources=()):
    seen, lines = set(), [story.get("description", ""), "", "Footage (Pexels License, free for commercial use):"]
    for tl in timeline:
        for s in tl["shots"]:
            if s.get("credit") and s["credit"]["url"] not in seen:
                seen.add(s["credit"]["url"])
                lines.append(f"- Video by {s['credit']['author']} on Pexels: {s['credit']['url']}")
    if sounds:
        lines += ["", "Music & sound effects (Freesound, CC0 public domain):"]
        lines += [f"- \"{x['name']}\" by {x['author']}: {x['url']}" for x in sounds]
    if data_sources:
        lines += ["", "Data:"] + [f"- {d}" for d in data_sources]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
