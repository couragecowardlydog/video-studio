"""A sourced quote or policy line, set apart from narration and illustrative graphics."""
from PIL import Image, ImageDraw

from ...core import FPS, MARGIN_X, TEXT_W, font
from ...design import HEADER_Y, PAPER, PAPER_INK
from ..text import El, fade, kicker_el, text_img, wrap
from . import register
from .base import Template


@register
class Quote(Template):
    name = "quote"
    purpose = "one short, attributed line from a document, policy, or verified statement"
    use_when = "the exact wording itself is evidence and the source is named"
    item_fields = ("label", "when")
    min_items = max_items = 1
    example = {"template": "quote", "title": "What the policy says", "note": "Source: PlayStation Support",
               "items": [{"label": "Digital purchases may be eligible for a refund.",
                          "when": "PlayStation refund policy", "cue": "eligible for a refund"}]}

    @classmethod
    def problems(cls, spec, vo=""):
        issues = super().problems(spec, vo)
        if not str(spec.get("note", "")).strip():
            issues.append("quote needs a source in note")
        return issues

    def setup(self):
        item = self.items[0]
        self.at = self.cue(item, 0.2)
        self.quote_lines = wrap(item["label"], font("serif", 60), TEXT_W - 100)[:4]
        self.source = item["when"]
        self.note = self.spec["note"]
        self.els = [kicker_el(self.spec.get("title", ""), MARGIN_X, HEADER_Y, 0.1)]

    def settled(self):
        return self.at + 0.5

    def draw(self, canvas, f):
        t, alpha = f / FPS, self.fade(f / FPS)
        p = max(0.0, min(1.0, (t - self.at) / 0.3))
        if p > 0:
            top, left, width, height = 500, MARGIN_X, TEXT_W, 575
            panel = Image.new("RGBA", (width, height), PAPER + (255,))
            d = ImageDraw.Draw(panel)
            d.rounded_rectangle((0, 0, width - 1, height - 1), 24, outline=(215, 215, 210, 255), width=2)
            yy = 72
            qfont = font("serif", 60)
            for line in self.quote_lines:
                d.text((50, yy), line, font=qfont, fill=PAPER_INK + (255,))
                yy += 76
            d.line((50, 390, width - 50, 390), fill=(215, 215, 210, 255), width=2)
            d.text((50, 420), self.source, font=font("bold", 34), fill=PAPER_INK + (255,))
            canvas.alpha_composite(fade(panel, p * alpha), (left, top))
            src, pad = text_img(self.note, font("regular", 30), PAPER_INK)
            canvas.alpha_composite(fade(src, p * alpha), (left + 50 - pad, top + 490 - pad))
        for el in self.els:
            el.draw(canvas, el.alpha(t) * alpha)
