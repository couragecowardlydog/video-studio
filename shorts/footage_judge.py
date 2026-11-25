"""Footage judge: looks at stock candidates' preview frames and scores how well each fits its line.

Title words are a poor relevance signal (Pexels' "tags" are empty and titles are loose), so before
anything is downloaded each shot's candidates are drawn as one numbered contact grid (3 frames per
clip) and scored 0-10 by the `vision` AI role. Any failure (no vision provider, budget, network)
returns None and the caller falls back to title matching: judging never breaks a render.
"""
import hashlib
import io
import json
import os
from concurrent.futures import ThreadPoolExecutor

from . import ai
from .providers import pexels

MAX_CANDIDATES = 24
FRAMES = (2, 7, 12)          # of Pexels' ~15 preview pictures: start, middle, end
CELL = 150
WORKERS = 4

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["clips"], "properties": {
    "clips": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["n", "fit", "why"],
        "properties": {"n": {"type": "integer"}, "fit": {"type": "integer"}, "why": {"type": "string"}}}}}}

PROMPT = """Video topic: {topic}
Narration over this shot: "{line}"
Editor's footage query: {query}
Each numbered row is one stock clip (3 frames: start, middle, end). Score every row 0-10 for how well it
fits THIS video at THIS line: on-topic for the story, the subject clearly visible, no wrong context
(e.g. a cake in a space video, food when the line is about headphones). 0-3 off-topic, 4-6 loosely
related, 7+ usable. "why": at most 8 words on what the clip shows."""


def grid(cands, cache_root):
    """One JPEG: a numbered row of preview frames per candidate. Returns (bytes, rows drawn)."""
    from PIL import Image, ImageDraw
    rows = []
    for c in cands:
        pics = c.get("pictures") or []
        if not pics:
            continue
        try:
            frames = [Image.open(io.BytesIO(pexels.preview(pics[min(f, len(pics) - 1)], cache_root))).convert("RGB")
                      for f in FRAMES]
        except Exception:
            continue
        rows.append((c, frames))
    if not rows:
        return None, []
    img = Image.new("RGB", (len(FRAMES) * CELL, len(rows) * CELL), "white")
    draw = ImageDraw.Draw(img)
    for i, (_, frames) in enumerate(rows):
        for j, frame in enumerate(frames):
            frame.thumbnail((CELL, CELL))
            img.paste(frame, (j * CELL, i * CELL))
        draw.rectangle([0, i * CELL, 34, i * CELL + 22], fill="yellow")
        draw.text((5, i * CELL + 5), str(i), fill="black")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return buf.getvalue(), [c for c, _ in rows]


def judge(job, cache_root, cache_dir):
    """{candidate id: {"fit", "why"}} for one shot, or None if it could not be judged."""
    cands = job["cands"][:MAX_CANDIDATES]
    if not cands:
        return {}
    settings = ai.registry.role_settings("vision")
    digest = hashlib.sha1(json.dumps([settings.get("model"), job["topic"], job["line"], job["query"],
                                      [c["id"] for c in cands]]).encode()).hexdigest()[:16]
    cache = os.path.join(cache_dir, f"judge_{digest}.json")
    if os.path.exists(cache):
        with open(cache) as f:
            return {int(k): v for k, v in json.load(f).items()}
    try:
        image, shown = grid(cands, cache_root)
        if not image:
            return None
        out = ai.text("vision").generate(PROMPT.format(**job), images=[image], schema=SCHEMA,
                                         schema_name="footage_fit")
    except Exception:
        return None
    scores = {}
    for row in out.data.get("clips", []):
        if 0 <= row.get("n", -1) < len(shown):
            scores[shown[row["n"]]["id"]] = {"fit": max(0, min(10, int(row["fit"]))), "why": row.get("why", "")[:80]}
    if not scores:
        return None
    os.makedirs(cache_dir, exist_ok=True)
    with open(cache, "w") as f:
        json.dump(scores, f)
    return scores


def rate(jobs, cache_root, cache_dir):
    """Judge every shot in parallel. jobs: [{topic, line, query, cands}] -> [scores or None]."""
    try:
        ai.registry.role_settings("vision")
    except KeyError:
        return [None] * len(jobs)
    with ThreadPoolExecutor(WORKERS) as pool:
        return list(pool.map(lambda j: judge(j, cache_root, cache_dir), jobs))
