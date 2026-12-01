"""A side-by-side comparison of two choices and their consequences."""
from PIL import Image, ImageDraw

from ...core import ACCENT, FPS, HIGHLIGHT, MARGIN_X, TEXT_W, WHITE, font
from ...design import HEADER_Y
from ..text import El, fade, kicker_el, text_img, wrap
from . import register
from .base import Template


@register
class TwoPaths(Template):
    name = "two_paths"
    purpose = "two distinct routes, choices, or outcomes shown side by side"
    use_when = "the narration contrasts exactly two possible routes or consequences"
    item_fields = ("label", "display")
    min_items = max_items = 2
    example = {"template": "two_paths", "title": "Two different questions",
               "items": [{"label": "Digital purchase", "display": "Store support reviews the refund",
                          "cue": "store support"},
                         {"label": "Console power", "display": "Hardware support assesses the PS5",
                          "cue": "hardware support"}]}

    def setup(self):
        self.panels = []
        gap, panel_w = 28, (TEXT_W - 28) // 2
        top, panel_h = 500, 575
        for i, item in enumerate(self.items):
            x = MARGIN_X + i * (panel_w + gap)
            at = self.cue(item, 0.25 + i * 0.45)
            self.panels.append({
                "x": x, "at": at, "color": ACCENT if i == 0 else HIGHLIGHT,
                "label": wrap(item["label"], font("bold", 40), panel_w - 48)[:3],
                "display": wrap(item["display"], font("medium", 38), panel_w - 48)[:4],
                "top": top, "height": panel_h, "width": panel_w,
            })
        self.els = [kicker_el(self.spec.get("title", ""), MARGIN_X, HEADER_Y, 0.1)]
        if self.spec.get("note"):
            note, pad = text_img(self.spec["note"], font("regular", 30), WHITE)
            self.els.append(El(note, MARGIN_X - pad, top + panel_h + 18 - pad, 0.3))

    def settled(self):
        return max(panel["at"] for panel in self.panels) + 0.5

    def draw(self, canvas, f):
        t, alpha = f / FPS, self.fade(f / FPS)
        for i, panel in enumerate(self.panels):
            p = max(0.0, min(1.0, (t - panel["at"]) / 0.25))
            if p <= 0:
                continue
            x, y = panel["x"], panel["top"]
            img = Image.new("RGBA", (panel["width"], panel["height"]), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            d.rounded_rectangle((0, 0, img.width - 1, img.height - 1), 24, fill=(11, 15, 20, 230),
                                outline=panel["color"] + (230,), width=4)
            d.rounded_rectangle((26, 28, 94, 96), 18, fill=panel["color"] + (255,))
            letter = "A" if i == 0 else "B"
            nf = font("bold", 40)
            d.text((60 - nf.getlength(letter) / 2, 38), letter, font=nf, fill=(11, 15, 20, 255))
            yy = 130
            for line in panel["label"]:
                d.text((28, yy), line, font=font("bold", 40), fill=WHITE + (255,))
                yy += 52
            yy += 30
            for line in panel["display"]:
                d.text((28, yy), line, font=font("medium", 38), fill=WHITE + (255,))
                yy += 50
            canvas.alpha_composite(fade(img, p * alpha), (x, y))
        for el in self.els:
            el.draw(canvas, el.alpha(t) * alpha)
