"""Director: turns a script into an edit plan - beat formats, cut points, montage, captions, emphasis.

The plan is validated against the renderer's real rules (cue phrases spoken in the VO, in order;
>= 0.5s per shot; chart only with real data), and anything invalid is dropped, not rendered.
"""
import json

from ...auto import _cue_ok
from ..playbook import KINDS
from . import B, I, Member, N, S, arr, enum, obj

SHOT = obj(query=S, at=S)
PLAN = obj(beats=arr(obj(index=I, kind=enum(KINDS), shots=arr(SHOT), montage=B, captions=B,
                         emphasis=arr(S), pause_before=N, ambience=S)),
           thumbnail_prompt=S, style_note=S)
WORDS_PER_SHOT = 3


class Director(Member):
    key = "director"
    title = "Director"
    schema_name = "edit_plan"

    def schema(self, **_):
        return PLAN

    def instructions(self, playbook=None, has_chart=False, lessons=(), **_):
        e = playbook["edit"]
        learned = "".join(f"\n  - \"{x['query']}\" got fit {x['fit']}/10 ({x.get('why') or 'off-topic'})"
                          for x in lessons or [])
        if learned:
            learned = "\n  Recent queries whose stock footage was judged off-topic - do not repeat them:" + learned
        return f"""You are a short-form video director/editor. Plan the edit for a vertical 9:16 documentary Short.
Archetype: {playbook['archetype']}. Rhythm: {e['rhythm']} (average shot ~{e['avg_shot_s']}s,
at most {e['max_shots_per_beat']} shots per beat). Graphics language: {e['graphics']}
Preferred beat formats: {e['preferred_kinds']}. Montage (fast cuts) suits: {e['montage_beats']}.
For each beat (keep the same index and order):
- kind: keep the writer's kind unless another format clearly tells it better.
  {"'chart' is allowed for ONE beat about the share price (real data exists)." if has_chart else "Do not use 'chart'."}
- shots: 1-{e['max_shots_per_beat']} shots. Each has a stock-footage query and 'at' = the exact word(s) of
  the vo where that shot cuts in ("" for the first). Queries: 2-4 words, the visible subject first plus at
  most one visual qualifier ("headphones on table", "tour bus highway"); Pexels vocabulary, no brands or
  people names, no mood/lighting/camera words. Show the story's own world: never film a metaphor literally
  (a "birthday" image in a space story still needs space footage).{learned}
  Cut on meaning: a new noun, a number, a contrast word ("but", "now").
  Shots must read on a phone: favour bright, lit, high-contrast subjects. Avoid near-black queries
  ("starry sky", "night sky", "dark room") - stock versions render as a black screen; ask for
  "milky way timelapse", "glowing nebula", "city lights at night" instead. The hook's first shot must pop.
- montage: true only for a burst of fast cuts (uses queries from shots).
- captions: word-by-word captions ({'on' if e['captions'] else 'off'} by default; off for hook/title/end cards).
- emphasis: 0-2 exact vo phrases to punch in on.
- pause_before: seconds of silence before the beat (0 usually; 0.5-0.9 before the turn or end).
- ambience: a short room-tone/ambience search that fits the beat ("" for none).
thumbnail_prompt: a vivid, text-free 9:16 image prompt for the cover (no real people, no logos)."""

    def run(self, tracer, playbook, beats, has_chart=False, lessons=()):
        prompt = json.dumps({"beats": [{"index": i, **b} for i, b in enumerate(beats)]}, indent=1)
        return self.ask(tracer, prompt, playbook=playbook, has_chart=has_chart, lessons=lessons)


def apply(beats, plan, playbook, has_chart=False):
    """Merge a validated edit plan into beats. Returns (beats, notes about anything dropped)."""
    notes, by_index = [], {p["index"]: p for p in plan.get("beats", [])}
    max_shots = playbook["edit"]["max_shots_per_beat"]
    chart_used = False
    out = []
    for i, b in enumerate(beats):
        b, p = dict(b), by_index.get(i)
        if not p:
            out.append(b)
            continue
        kind = p.get("kind") or b["kind"]
        if kind == "chart" and (not has_chart or chart_used):
            notes.append(f"beat {i}: chart dropped (no data or already used)")
            kind = b["kind"]
        if kind != b["kind"] and kind in ("stat", "headline") and not _has_fields(b, kind):
            notes.append(f"beat {i}: {kind} lacks required fields; kept {b['kind']}")
            kind = b["kind"]
        if kind == "chart":
            chart_used = True
            b["series"] = "main"
        b["kind"] = kind
        vo = b.get("vo", "")
        limit = max(1, min(max_shots, len(vo.split()) // WORDS_PER_SHOT))
        shots, last_pos = [], -1
        for k, s in enumerate(p.get("shots", [])[:limit]):
            query, at = s.get("query", "").strip(), s.get("at", "").strip()
            if not query:
                continue
            if k == 0 or not at:
                at = ""
            elif not _cue_ok(at, vo) or _pos(at, vo) <= last_pos:
                notes.append(f"beat {i}: cut cue '{at}' not in vo order; shot dropped")
                continue
            if at:
                last_pos = _pos(at, vo)
            shots.append({"query": query, "at": at} if at else {"query": query})
        if shots and kind != "chart":
            b["shots"] = shots
            b["queries"] = list(dict.fromkeys([s["query"] for s in shots] + b.get("queries", [])))[:4]
            if p.get("montage") and len(b["queries"]) >= 2:
                b["montage"] = True
                b.pop("shots")
        b["captions"] = bool(p.get("captions")) and kind not in ("hook", "title", "end")
        emphasis = [e for e in p.get("emphasis", []) if e and _cue_ok(e, vo)][:2]
        if emphasis:
            b["emphasis"] = emphasis
        pause = float(p.get("pause_before") or 0)
        if 0 < pause <= 1.2 and i > 0:
            b["pause_before"] = round(pause, 2)
        if p.get("ambience"):
            b["ambience"] = {"query": p["ambience"]}
        out.append(b)
    return out, notes


def _pos(phrase, vo):
    norm = lambda s: " ".join("".join(c for c in w.lower() if c.isalnum()) for w in s.replace("-", " ").split())
    return norm(vo).find(norm(phrase))


def _has_fields(b, kind):
    return bool(b.get("value")) if kind == "stat" else bool(b.get("source") and b.get("text"))
