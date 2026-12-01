"""Timeline: dated steps light up one by one, the step that changed highlighted."""
from PIL import Image, ImageDraw

from ...core import ACCENT, FPS, GREY, RED, WHITE, ease_out, font
from ...design import HEADER_Y
from ..text import El, fade, kicker_el, text_img, wrap

from . import register
from .base import Template

X_LINE, X_TEXT, TOP, BOTTOM = 130, 200, 470, 1160


@register
class Timeline(Template):
    name = "timeline"
    purpose = "a vertical timeline of 2-5 dated steps that light up in order"
    use_when = "the narration moves through a sequence of dates or times (announced -> storm -> new date)"
    item_fields = ("when", "label")
    min_items, max_items = 2, 5
    example = {"template": "timeline", "title": "A two-day delay", "highlight": 2,
               "items": [{"when": "Wed, Nov 25", "label": "Macy's moves the parade", "cue": "on wednesday"},
                         {"when": "Thu, Nov 26", "label": "Storm gusts up to 65 mph", "cue": "thursday"},
                         {"when": "Sat, Nov 28", "label": "Parade steps off, 8:30 a.m.", "cue": "saturday"}]}

    def setup(self):
        n = len(self.items)
        gap = (BOTTOM - TOP) / max(1, n - 1) if n > 1 else 0
        step = min(0.9, 0.6 * self.duration / n)
        hi = self.spec.get("highlight", -1)
        self.steps, last = [], 0.1
        for k, item in enumerate(self.items):
            t = max(last, self.cue(item, 0.25 + k * step) - 0.1)
            last = t + 0.25
            y = TOP + k * gap
            color = RED if k == hi else ACCENT
            when, wp = text_img(item["when"].upper(), font("bold", 40), color, tracking=2)
            fnt = font("medium", 46)
            els = [El(when, X_TEXT - wp, y - 34 - wp, t)]
            for i, line in enumerate(wrap(item["label"], fnt, 820)[:2]):
                img, pad = text_img(line, fnt, WHITE if k == hi or hi < 0 else GREY)
                els.append(El(img, X_TEXT - pad, y + 18 + i * 54 - pad, t + 0.08))
            self.steps.append({"t": t, "y": y, "color": color, "big": k == hi, "els": els})
        self.events = [(s["t"], "hit") for s in self.steps if s["big"]]
        self.els = [kicker_el(self.spec.get("title", ""), 72, HEADER_Y, 0.1)]

    def settled(self):
        return self.steps[-1]["t"] + 0.6

    def draw(self, canvas, f):
        t = f / FPS
        a = self.fade(t)
        for e in self.els:
            e.draw(canvas, e.alpha(t) * a)
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        y0, y1 = self.steps[0]["y"], self.steps[-1]["y"]
        d.line((X_LINE, y0, X_LINE, y1), fill=(255, 255, 255, 50), width=6)
        reach = y0
        for s, nxt in zip(self.steps, self.steps[1:] + [None]):
            if nxt and t > s["t"]:
                reach = s["y"] + (nxt["y"] - s["y"]) * ease_out((t - s["t"]) / max(0.2, nxt["t"] - s["t"]))
        d.line((X_LINE, y0, X_LINE, reach), fill=ACCENT + (255,), width=6)
        for s in self.steps:
            p = ease_out((t - s["t"]) / 0.25)
            if p <= 0:
                continue
            r = (22 if s["big"] else 16) * (0.6 + 0.4 * p)
            d.ellipse((X_LINE - r, s["y"] - r, X_LINE + r, s["y"] + r), fill=s["color"] + (int(255 * p),))
            if s["big"]:
                ring = 22 + 18 * ease_out((t - s["t"]) / 0.6)
                d.ellipse((X_LINE - ring, s["y"] - ring, X_LINE + ring, s["y"] + ring),
                          outline=s["color"] + (int(200 * max(0.0, 1 - (t - s["t"]) / 0.6)),), width=4)
        canvas.alpha_composite(fade(layer, a))
        for s in self.steps:
            for e in s["els"]:
                e.draw(canvas, e.alpha(t) * a)
