"""Text and layer primitives shared by all graphics."""
import re

from PIL import Image, ImageDraw, ImageFilter

from ..core import ACCENT, H, W, ease_out, font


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


def text_img(text, fnt, fill, tracking=0, shadow=True, shadow_strength=0.75):
    """Tight RGBA image of one line of text (with a soft drop shadow); returns (img, pad)."""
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
            d.text((x, pad), c, font=fnt, fill=fill)
            x += cw
    else:
        d.text((pad, pad), text, font=fnt, fill=fill)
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

    def __init__(self, img, x, y, t_in, slide=22, fade=0.3):
        self.img, self.x, self.y, self.t_in, self.slide, self.fade = img, int(x), int(y), t_in, slide, fade

    def alpha(self, t):
        return ease_out((t - self.t_in) / self.fade)

    def draw(self, canvas, a):
        if a > 0:
            canvas.alpha_composite(fade(self.img, a), (self.x, self.y + int(round(self.slide * (1 - a)))))


def gradient(kind):
    """Full-frame darkening so white text reads on any footage."""
    g = Image.new("L", (1, H))
    for yy in range(H):
        if kind == "lower":
            v = ease_out(max(0, (yy - 900) / 700)) * 200
        elif kind == "top":
            v = max(ease_out(max(0, (700 - yy) / 600)) * 170, ease_out(max(0, (yy - 1050) / 450)) * 150)
        elif kind == "captions":
            v = ease_out(max(0, (yy - 1000) / 400)) * 150
        else:
            d = max(0, abs(yy - 750) - 400) / 600
            v = 175 - 70 * min(1, d)
        g.putpixel((0, yy), int(v))
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    img.putalpha(g.resize((W, H)))
    return img


def kicker_el(text, x, y, t_in, color=ACCENT):
    img, pad = text_img(text.upper(), font("bold", 32), color, tracking=3)
    return El(img, x - pad, y - pad, t_in)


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


def source_el(source, x, y, t_in):
    img, pad = text_img(f"Source: {source}", font("regular", 32), (190, 196, 204))
    return El(img, x - pad, y - pad, t_in)

