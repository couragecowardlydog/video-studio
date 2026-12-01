"""Template contract for code-generated graphic beats (maps, comparisons, counters, timelines...).

A template turns a small JSON spec written by the picture editor into an animated full-frame graphic,
timed to the narration. To add one, drop a module in this package with a `@register`ed subclass of
Template: the renderer, story validation and the director's catalogue pick it up automatically.

Spec (one flat shape for every template, so agents fill a single schema):
  {"template": name, "title": kicker above the graphic, "note": small source/footnote line,
   "highlight": item index to emphasise (-1 none), "route": bool (maps),
   "items": [{"label", "value": number, "display": "3.5M", "when", "place", "cue": vo words}]}
"""
from ...core import FPS, norm_word
from ...timeline import find_phrase

MAX_TITLE, MAX_LABEL = 44, 60


def spoken(phrase, vo):
    want = [norm_word(w) for w in str(phrase).split() if norm_word(w)]
    have = [norm_word(w) for w in str(vo).split() if norm_word(w)]
    return bool(want) and any(have[i:i + len(want)] == want for i in range(len(have) - len(want) + 1))


class Template:
    name = ""
    purpose = ""        # what it shows - the director reads this
    use_when = ""       # the narration moment it suits
    item_fields = ()    # required per item
    min_items, max_items = 1, 1
    numeric = False     # items need a positive numeric value
    example = {}

    @classmethod
    def describe(cls):
        return {"template": cls.name, "shows": cls.purpose, "use_when": cls.use_when,
                "items": f"{cls.min_items}-{cls.max_items} with {', '.join(cls.item_fields)}", "example": cls.example}

    @classmethod
    def problems(cls, spec, vo=""):
        """Concrete reasons this spec cannot be rendered (empty = renderable)."""
        out, items = [], spec.get("items") or []
        if not cls.min_items <= len(items) <= cls.max_items:
            out.append(f"{cls.name} needs {cls.min_items}-{cls.max_items} items (got {len(items)})")
        if len(spec.get("title", "")) > MAX_TITLE:
            out.append(f"title longer than {MAX_TITLE} characters")
        for k, item in enumerate(items):
            missing = [f for f in cls.item_fields if not str(item.get(f, "")).strip()]
            if missing:
                out.append(f"item {k} lacks {missing}")
            if len(str(item.get("label", ""))) > MAX_LABEL:
                out.append(f"item {k} label longer than {MAX_LABEL} characters")
            if cls.numeric and not (isinstance(item.get("value"), (int, float)) and item["value"] > 0):
                out.append(f"item {k} needs a positive numeric value")
            if item.get("cue") and vo and not spoken(item["cue"], vo):
                out.append(f"item {k} cue '{item['cue']}' is not spoken in the beat")
        return out

    def __init__(self, spec, frames, tokens=(), t0=0.0):
        self.spec, self.frames, self.events = spec, frames, []
        self.items = spec.get("items") or []
        self.audit_text = " ".join(
            [str(spec.get("title", "")), str(spec.get("note", ""))] +
            [str(item.get(key, "")) for item in self.items for key in ("label", "display", "when", "place")]
        ).strip()
        self.tokens = [{**t, "s": t["s"] - t0, "e": t.get("e", t["s"]) - t0} for t in tokens]
        self.duration = frames / FPS
        self.setup()

    def setup(self):
        pass

    def cue(self, item, default):
        """Seconds into the beat when the narrator says item['cue'] (default if absent or unspoken)."""
        hit = find_phrase(self.tokens, item.get("cue", "")) if item.get("cue") else None
        return self.tokens[hit[0]]["s"] if hit else default

    def settled(self):
        """Seconds after which nothing moves until the fade-out (lets the encoder reuse frames)."""
        return self.duration

    def frame_state(self, f):
        t = f / FPS
        if t >= self.duration - 0.25:
            return ("out", f)
        return ("t", min(f, int(self.settled() * FPS) + 1))

    def fade(self, t):
        return max(0.0, min(1.0, (self.duration - t) / 0.25))

    def draw(self, canvas, f):
        raise NotImplementedError
