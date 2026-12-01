"""A short, ordered sequence of explanatory steps."""
from PIL import Image, ImageDraw

from ...core import ACCENT, FPS, MARGIN_X, WHITE, ease_out, font
from ...design import HEADER_Y, SAFE_BOTTOM, TEXT_W
from ..text import El, fade, kicker_el, text_img, wrap
from . import register
from .base import Template


@register
class Steps(Template):
    name = "steps"
    purpose = "two to five concise steps in a cause, process, or case sequence"
    use_when = "the narration explains what happens in order"
    item_fields = ("label",)
    min_items, max_items = 2, 5
    example = {"template": "steps", "title": "How the refund works",
               "items": [{"label": "Buy the digital game", "cue": "buy the digital game"},
                         {"label": "Contact store support", "cue": "contact store support"},
                         {"label": "The console is assessed separately", "cue": "assessed separately"}]}

    def setup(self):
        top, bottom = 470, min(1120, SAFE_BOTTOM - 120)
        gap = (bottom - top) / max(1, len(self.items) - 1)
        self.steps = []
        prior = 0.0
        for i, item in enumerate(self.items):
            at = max(prior, self.cue(item, 0.2 + i * min(0.55, self.duration / len(self.items))))
            prior = at + 0.12
            lines = wrap(item["label"], font("medium", 46), TEXT_W - 180)[:2]
            self.steps.append({"at": at, "y": top + i * gap, "lines": lines})
        self.els = [kicker_el(self.spec.get("title", ""), MARGIN_X, HEADER_Y, 0.1)]

    def settled(self):
        return self.steps[-1]["at"] + 0.5

    def draw(self, canvas, f):
        t, alpha = f / FPS, self.fade(f / FPS)
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        x = MARGIN_X + 34
        d.line((x, self.steps[0]["y"], x, self.steps[-1]["y"]), fill=(255, 255, 255, 80), width=5)
        for i, step in enumerate(self.steps, 1):
            p = ease_out((t - step["at"]) / 0.25)
            if p <= 0:
                continue
            y = step["y"]
            d.ellipse((x - 24, y - 24, x + 24, y + 24), fill=ACCENT + (int(255 * p),))
            num = f"{i:02d}"
            nf = font("bold", 30)
            nw = nf.getlength(num)
            d.text((x - nw / 2, y - 18), num, font=nf, fill=(11, 15, 20, int(255 * p)))
            for li, line in enumerate(step["lines"]):
                img, pad = text_img(line, font("medium", 46), WHITE)
                canvas.alpha_composite(fade(img, p * alpha), (x + 54 - pad, int(y - 32 + li * 58 - pad)))
        canvas.alpha_composite(fade(layer, alpha))
        for el in self.els:
            el.draw(canvas, el.alpha(t) * alpha)
