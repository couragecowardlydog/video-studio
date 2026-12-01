"""A compact list of takeaways that closes the explanation."""
from PIL import Image, ImageDraw

from ...core import ACCENT, FPS, MARGIN_X, TEXT_W, WHITE, font
from ...design import HEADER_Y
from ..text import El, fade, kicker_el, text_img, wrap
from . import register
from .base import Template


@register
class Recap(Template):
    name = "recap"
    purpose = "two to four concise points that resolve the story's question"
    use_when = "the narration summarizes what the viewer should remember"
    item_fields = ("label",)
    min_items, max_items = 2, 4
    example = {"template": "recap", "title": "The distinction",
               "items": [{"label": "A game refund concerns the purchase"},
                         {"label": "A console diagnosis concerns the hardware"},
                         {"label": "One does not prove the other is broken"}]}

    def setup(self):
        top, bottom = 490, 1120
        self.rows = []
        gap = (bottom - top) / len(self.items)
        prior = 0.0
        for i, item in enumerate(self.items):
            at = max(prior, self.cue(item, 0.2 + i * min(0.5, self.duration / len(self.items))))
            prior = at + 0.12
            self.rows.append({"at": at, "y": top + i * gap,
                              "lines": wrap(item["label"], font("medium", 46), TEXT_W - 150)[:2]})
        self.els = [kicker_el(self.spec.get("title", ""), MARGIN_X, HEADER_Y, 0.1)]

    def settled(self):
        return self.rows[-1]["at"] + 0.5

    def draw(self, canvas, f):
        t, alpha = f / FPS, self.fade(f / FPS)
        for i, row in enumerate(self.rows, 1):
            p = max(0.0, min(1.0, (t - row["at"]) / 0.25))
            if p <= 0:
                continue
            y = row["y"]
            circle = Image.new("RGBA", (74, 74), (0, 0, 0, 0))
            d = ImageDraw.Draw(circle)
            d.ellipse((2, 2, 72, 72), fill=ACCENT + (255,))
            number = f"{i:02d}"
            nf = font("bold", 30)
            d.text(((74 - nf.getlength(number)) / 2, 19), number, font=nf, fill=(11, 15, 20, 255))
            canvas.alpha_composite(fade(circle, p * alpha), (MARGIN_X, int(y - 16)))
            for li, line in enumerate(row["lines"]):
                img, pad = text_img(line, font("medium", 46), WHITE)
                canvas.alpha_composite(fade(img, p * alpha),
                                       (MARGIN_X + 108 - pad, int(y - 10 + li * 58 - pad)))
        for el in self.els:
            el.draw(canvas, el.alpha(t) * alpha)
