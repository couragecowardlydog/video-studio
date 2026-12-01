"""Counter: one figure counts up to its value as the narrator says it, with what it measures."""
from ...core import ACCENT, FPS, MARGIN_X, TEXT_W, WHITE, ease_out, role
from ..text import (KICKER_H, El, fade, fit_stat, kicker_el, lines_els, parse_stat, meta_el, qualifier_el,
                    split_qualifier, text_img, wrap)
from . import register
from .base import Template

COUNT_S = 1.2


@register
class Counter(Template):
    name = "counter"
    purpose = "one big figure counting up, with a line saying what it measures"
    use_when = "the narrator lands the single number that shows the story's scale"
    item_fields = ("label", "display")
    numeric = True
    example = {"template": "counter", "title": "Who turns out", "note": "NYC events office estimate",
               "items": [{"value": 3500000, "display": "3.5M", "label": "people usually line the route",
                          "cue": "three and a half million"}]}

    def setup(self):
        item = self.items[0]
        qual, figure = split_qualifier(item["display"])
        parsed = parse_stat(figure)
        self.pre, self.num, self.suf, self.dec, self.commas = parsed or ("", float(item["value"]), "", 0, True)
        self.t_count = max(0.15, self.cue(item, 0.3) - 0.2)
        self.events = [(self.t_count + COUNT_S, "hit")]
        top = 540
        self.els = [kicker_el(self.spec.get("title", ""), MARGIN_X, top, 0.15)]
        y = top + KICKER_H + 30
        if qual:
            self.els.append(qualifier_el(qual, MARGIN_X, y, 0.2))
            y += 64
        # Fit the widest rendering (the final value) so the figure never shifts or clips while counting.
        self.font, size = fit_stat(f"{self.pre}{self.num:,.{self.dec}f}{self.suf}" if self.commas
                                   else f"{self.pre}{self.num:.{self.dec}f}{self.suf}")
        self.y_fig = y
        fnt, lh = role("stat_label")
        label_y = y + int(size * 1.15) + 20
        lines = wrap(item["label"], fnt, TEXT_W)
        self.els += lines_els(lines, fnt, WHITE, MARGIN_X, label_y, lh, self.t_count + 0.5)
        if self.spec.get("note"):
            self.els.append(meta_el(self.spec["note"], MARGIN_X, label_y + len(lines) * lh + 20, self.t_count + 0.8))

    def settled(self):
        return self.t_count + COUNT_S + 0.9

    def value_at(self, t):
        v = self.num * ease_out((t - self.t_count) / COUNT_S)
        text = f"{v:,.{self.dec}f}" if self.commas else f"{v:.{self.dec}f}"
        return f"{self.pre}{text}{self.suf}"

    def draw(self, canvas, f):
        t = f / FPS
        a = self.fade(t)
        for e in self.els:
            e.draw(canvas, e.alpha(t) * a)
        if t >= self.t_count - 0.1:
            img, pad = text_img(self.value_at(t), self.font, ACCENT)
            canvas.alpha_composite(fade(img, a * ease_out((t - self.t_count + 0.1) / 0.2)),
                                   (MARGIN_X - pad, self.y_fig - pad))
