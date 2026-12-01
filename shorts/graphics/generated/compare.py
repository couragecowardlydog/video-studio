"""Compare: 2-4 bars grow to their values so the viewer sees the gap (forecast vs limit, then vs now)."""
from PIL import Image, ImageDraw

from ...core import ACCENT, FPS, GREY, MARGIN_X, RED, TEXT_W, WHITE, ease_in_out, ease_out, font
from ...design import HEADER_Y
from ..text import El, fade, kicker_el, text_img, wrap
from . import register
from .base import Template

GROW_S, STAGGER_S, TOP, ROW = 0.8, 0.35, 520, 200
BAR_H, BAR_W = 72, TEXT_W - 40


@register
class Compare(Template):
    name = "compare"
    purpose = "horizontal bars that grow to each value, the highlighted one in colour"
    use_when = "the narrator sets two to four numbers of the same unit against each other (X is nearly double Y)"
    item_fields = ("label", "display")
    min_items, max_items = 2, 4
    numeric = True
    example = {"template": "compare", "title": "Why the balloons can't fly", "highlight": 0,
               "note": "NYC Emergency Management forecast; city balloon rule",
               "items": [{"label": "Forecast gusts", "value": 65, "display": "65 mph", "cue": "sixty five"},
                         {"label": "Balloon limit", "value": 34, "display": "34 mph", "cue": "thirty four"}]}

    def setup(self):
        top = max(i["value"] for i in self.items)
        hi = self.spec.get("highlight", -1)
        self.rows = []
        t_first = self.cue(self.items[0], 0.3)
        for k, item in enumerate(self.items):
            t = max(self.cue(item, t_first + k * STAGGER_S), t_first + k * STAGGER_S) - 0.15
            y = TOP + k * ROW
            lab, lp = text_img(item["label"], font("medium", 44), WHITE)
            val, vp = text_img(item["display"], font("bold", 56), WHITE)
            self.rows.append({"t": max(0.1, t), "y": y, "w": BAR_W * item["value"] / top,
                              "color": (RED if k == hi else ACCENT) if hi >= 0 else ACCENT,
                              "label": El(lab, MARGIN_X - lp, y - lp, max(0.1, t - 0.2)), "value": (val, vp)})
        self.events = [(r["t"] + GROW_S, "hit") for r in self.rows]
        self.els = [kicker_el(self.spec.get("title", ""), MARGIN_X, HEADER_Y, 0.1)]
        if self.spec.get("note"):
            fnt = font("regular", 30)
            for i, line in enumerate(wrap(self.spec["note"], fnt, TEXT_W)[:2]):
                img, pad = text_img(line, fnt, GREY)
                self.els.append(El(img, MARGIN_X - pad, TOP + len(self.items) * ROW + 10 + i * 40 - pad,
                                   self.rows[-1]["t"] + GROW_S))

    def settled(self):
        return self.rows[-1]["t"] + GROW_S + 0.4

    def draw(self, canvas, f):
        t = f / FPS
        a = self.fade(t)
        for e in self.els:
            e.draw(canvas, e.alpha(t) * a)
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for r in self.rows:
            r["label"].draw(canvas, r["label"].alpha(t) * a)
            p = ease_in_out((t - r["t"]) / GROW_S)
            y = r["y"] + 70
            d.rounded_rectangle((MARGIN_X, y, MARGIN_X + BAR_W, y + BAR_H), 10, fill=(255, 255, 255, 26))
            if p > 0:
                d.rounded_rectangle((MARGIN_X, y, MARGIN_X + max(BAR_H, r["w"] * p), y + BAR_H), 10,
                                    fill=r["color"] + (255,))
        canvas.alpha_composite(fade(layer, a))
        for r in self.rows:
            p = ease_out((t - r["t"] - GROW_S * 0.6) / 0.3)
            if p > 0:
                img, pad = r["value"]
                x = MARGIN_X + min(r["w"] + 20, BAR_W - img.width + 2 * pad)
                inside = r["w"] + 20 + img.width - 2 * pad > BAR_W
                if inside:
                    x = MARGIN_X + r["w"] - (img.width - 2 * pad) - 20
                canvas.alpha_composite(fade(img, p * a), (int(x - pad), r["y"] + 70 + BAR_H // 2 - img.height // 2))
