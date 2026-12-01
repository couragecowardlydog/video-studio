"""Text and layer primitives shared by all graphics."""
import re

from PIL import Image, ImageDraw, ImageFilter

from ..core import ACCENT, BG, GREY, H, W, ease_out, font, role
from ..design import ENTER, KICKER_TRACKING, SCRIMS, STAT_MIN


def wrap(text, fnt, max_w):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and fnt.getlength(trial) > max_w:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + ([line] if line else [])


def text_img(text, fnt, fill, tracking=0, shadow=True, shadow_strength=0.75, stroke=0):
    """Tight RGBA image of one line of text (soft drop shadow, optional dark outline); returns (img, pad)."""
    if tracking:
        widths = [fnt.getlength(c) + tracking for c in text]
        w = int(sum(widths)) + 1
    else:
        w = int(fnt.getlength(text)) + 1
    asc, desc = fnt.getmetrics()
    pad = 24
    img = Image.new("RGBA", (w + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if tracking:
        x = pad
        for c, cw in zip(text, widths):
            d.text((x, pad), c, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
            x += cw
    else:
        d.text((pad, pad), text, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sh.putalpha(img.getchannel("A").filter(ImageFilter.GaussianBlur(8))
                    .point(lambda v: int(min(255, v * shadow_strength))))
        base = Image.new("RGBA", img.size, (0, 0, 0, 0))
        base.alpha_composite(sh, (3, 4))
        base.alpha_composite(img)
        img = base
    return img, pad


def fade(img, a):
    if a >= 0.999:
        return img
    out = img.copy()
    out.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return out


class El:
    """A static graphic at (x, y) that animates in at `t_in` seconds into its beat."""

    def __init__(self, img, x, y, t_in, slide=22, fade=ENTER):
        self.img, self.x, self.y, self.t_in, self.slide, self.fade = img, int(x), int(y), t_in, slide, fade

    def alpha(self, t):
        return ease_out((t - self.t_in) / self.fade)

    def draw(self, canvas, a):
        if a > 0:
            canvas.alpha_composite(fade(self.img, a), (self.x, self.y + int(round(self.slide * (1 - a)))))


def gradient(kind):
    """Full-frame darkening (stops in design.SCRIMS) so white text reads on any footage."""
    stops = SCRIMS.get(kind, SCRIMS["center"])
    g = Image.new("L", (1, H))
    for yy in range(H):
        for (y0, a0), (y1, a1) in zip(stops, stops[1:]):
            if y0 <= yy <= y1:
                t = (yy - y0) / max(1, y1 - y0)
                g.putpixel((0, yy), int(a0 + (a1 - a0) * (3 * t * t - 2 * t * t * t)))
                break
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    img.putalpha(g.resize((W, H)))
    return img


def kicker_el(text, x, y, t_in, color=ACCENT):
    """Chapter label as a solid chip with dark ink: legible on any footage (7:1 on the accent)."""
    fnt, _ = role("kicker")
    label = text.upper()
    pad_x, pad_y = 22, 10
    tw = int(sum(fnt.getlength(c) + KICKER_TRACKING for c in label))
    asc, desc = fnt.getmetrics()
    chip = Image.new("RGBA", (tw + 2 * pad_x, asc + desc + 2 * pad_y), (0, 0, 0, 0))
    d = ImageDraw.Draw(chip)
    d.rounded_rectangle((0, 0, chip.width - 1, chip.height - 1), chip.height // 2, fill=color + (255,))
    cx = pad_x
    for c in label:
        d.text((cx, pad_y), c, font=fnt, fill=BG + (255,))
        cx += fnt.getlength(c) + KICKER_TRACKING
    return El(chip, x, y, t_in)


KICKER_H = 62                # rendered chip height for the kicker role


def accent_bar(x, y, w, h, t_in, color=ACCENT):
    return El(Image.new("RGBA", (w, h), color + (255,)), x, y, t_in, slide=0)


def lines_els(lines, fnt, fill, x, y, lh, t0, stagger=0.12, center=False):
    els = []
    for i, line in enumerate(lines):
        img, pad = text_img(line, fnt, fill)
        lx = (W - img.width) // 2 if center else x - pad
        els.append(El(img, lx, y + i * lh - pad, t0 + i * stagger))
    return els


def parse_stat(value):
    m = re.match(r"^([^\d]*)([\d,]*\.?\d+)(.*)$", value.replace("−", "-"))
    if not m:
        return None
    pre, num, suf = m.groups()
    decimals = len(num.split(".")[1]) if "." in num else 0
    return pre, float(num.replace(",", "")), suf, decimals, "," in num


QUALIFIERS = ("more than", "over", "about", "around", "nearly", "almost", "roughly", "at least", "up to", "under")


def split_qualifier(value):
    """'More than 39 million' -> ('More than', '39 million'): the hedge reads small above the figure."""
    low = value.lower()
    for q in QUALIFIERS:
        if low.startswith(q + " "):
            return value[:len(q)], value[len(q) + 1:]
    return "", value


def fit_stat(value, max_w=860):
    """The stat font at the largest design size that fits `value` on one line."""
    from ..core import TYPE
    face, size, _ = TYPE["stat"]
    size = max(STAT_MIN, size)
    while size > STAT_MIN and font(face, size).getlength(value) > max_w:
        size -= 8
    width = font(face, size).getlength(value)
    if width > max_w:       # past the design minimum (a long value, or a wider fallback font): fit it anyway
        size = int(size * max_w / width)
        while size > 1 and font(face, size).getlength(value) > max_w:
            size -= 1
    return font(face, size), size


def qualifier_el(text, x, y, t_in):
    img, pad = text_img(text.upper(), role("qualifier")[0], GREY, tracking=3, shadow_strength=1.2)
    return El(img, x - pad, y - pad, t_in)


def meta_el(text, x, y, t_in):
    img, pad = text_img(text, role("meta")[0], GREY, shadow_strength=1.2)
    return El(img, x - pad, y - pad, t_in)


def source_el(source, x, y, t_in):
    return meta_el(f"Source: {source}", x, y, t_in)

