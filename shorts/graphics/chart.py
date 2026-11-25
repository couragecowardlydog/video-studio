"""Animated data chart beats: the line draws on, marks pop in, consecutive chart beats continue the line."""
import datetime as dt
import math

from PIL import Image, ImageDraw, ImageFilter

from ..core import ACCENT, FPS, GREEN, GREY, MARGIN_X, RED, W, WHITE, clamp01, ease_in_out, ease_out, font
from ..providers.market import resolve
from ..timeline import find_phrase
from .text import El, accent_bar, fade, kicker_el, text_img

CX0, CX1, CY0, CY1 = MARGIN_X, W - MARGIN_X - 40, 640, 1140
CALLOUT_Y = 330


def _nice_scale(vmax):
    """(step, top): gridline step giving 3-7 lines with the least empty headroom above the data."""
    mag = 10 ** math.floor(math.log10(vmax))
    steps = [m * mag / 10 ** k for k in (0, 1) for m in (1, 2, 2.5, 5)]
    options = [(math.ceil(vmax / st) * st, st) for st in steps if 3 <= math.ceil(vmax / st) <= 7]
    top, step = min(options)
    return step, top


def fmt_value(v, cfg):
    dec = cfg.get("decimals", 2)
    return f"{cfg.get('prefix', '')}{v:,.{dec}f}{cfg.get('suffix', '')}"


def fmt_date(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.strftime('%b')} {d.day}, {d.year}"


class ChartGraphics:
    def __init__(self, beat, frames, pts, cfg, reveal_from, cont_in, cont_out, tokens=(), t0=0.0):
        self.beat, self.frames, self.pts, self.cfg = beat, frames, pts, cfg
        self.tokens = [{**t, "s": t["s"] - t0} for t in tokens]
        self.cont_in, self.cont_out = cont_in, cont_out
        self.n = len(pts)
        self.r0 = reveal_from
        self.r1 = float(resolve(pts, beat.get("until", "last")))
        dur = frames / FPS
        self.rev_t0, self.rev_d = 0.15, min(2.2, max(0.6, 0.5 * dur)) if self.r1 > self.r0 else 0.0
        cues = [self.cue_time(m["cue"], None) for m in beat.get("marks", []) if m.get("cue")]
        cues = [c for c in cues if c is not None]
        if cues and self.rev_d:
            # The line must have finished drawing by the time the narrator says the first number.
            self.rev_d = min(self.rev_d, max(0.5, min(cues) - 0.1 - self.rev_t0))
        self.step, self.ymax = _nice_scale(max(p[1] for p in pts) * 1.05)
        self.base = self._base()

        t_in = -1 if cont_in else 0.1
        self.els = [accent_bar(MARGIN_X, 200, 96, 8, t_in),
                    kicker_el(beat.get("kicker") or cfg.get("title", ""), MARGIN_X, 232, t_in)]
        self.marks = []
        for m in beat.get("marks", []):
            self.marks.append(self._mark(m))
        # A change callout makes way for the next one.
        changes = [m for m in self.marks if m["type"] == "change"]
        for m, nxt in zip(changes, changes[1:]):
            m["t_out"] = nxt["t"] - 0.05
        self.events = [(m["t"], "hit") for m in changes]

    # --- geometry ---
    def xy(self, i):
        x = CX0 + (CX1 - CX0) * i / max(1, self.n - 1)
        y = CY1 - (CY1 - CY0) * self.pts[int(round(i))][1] / self.ymax if i == int(i) else None
        if y is None:
            a, b = int(i), min(int(i) + 1, self.n - 1)
            v = self.pts[a][1] + (self.pts[b][1] - self.pts[a][1]) * (i - a)
            y = CY1 - (CY1 - CY0) * v / self.ymax
        return x, y

    def reveal(self, t):
        if not self.rev_d:
            return self.r1
        return self.r0 + (self.r1 - self.r0) * ease_in_out((t - self.rev_t0) / self.rev_d)

    def time_of(self, idx):
        """Seconds into the beat when the line reaches data index idx."""
        if idx <= self.r0 or not self.rev_d:
            return self.rev_t0
        p = clamp01((idx - self.r0) / (self.r1 - self.r0))
        lo, hi = 0.0, 1.0
        for _ in range(30):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if ease_in_out(mid) < p else (lo, mid)
        return self.rev_t0 + self.rev_d * hi

    def cue_time(self, phrase, default):
        hit = find_phrase(self.tokens, phrase)
        if hit:
            return self.tokens[hit[0]]["s"] - 0.05
        if self.tokens:
            raise SystemExit(f"Chart cue {phrase!r} not found in this beat's narration")
        return default

    # --- static layers ---
    def _base(self):
        img = Image.new("RGBA", (W, 1920), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        lab = font("regular", 28)
        v = 0
        while v <= self.ymax + 1e-9:
            y = CY1 - (CY1 - CY0) * v / self.ymax
            d.line((CX0, y, CX1, y), fill=(255, 255, 255, 70 if v == 0 else 34), width=2)
            d.text((CX0, y - 38), fmt_value(v, {**self.cfg, "decimals": 0}), font=lab, fill=GREY + (255,))
            v += self.step
        last_month = None
        for i, (iso, _) in enumerate(self.pts):
            d_ = dt.date.fromisoformat(iso)
            if (d_.year, d_.month) != last_month:
                if last_month is not None and d_.month % 3 == 1:
                    x = CX0 + (CX1 - CX0) * i / (self.n - 1)
                    txt = d_.strftime("%b") if d_.month != 1 else str(d_.year)
                    d.line((x, CY1, x, CY1 + 12), fill=(255, 255, 255, 90), width=2)
                    d.text((x - lab.getlength(txt) / 2, CY1 + 20), txt, font=lab, fill=GREY + (255,))
                last_month = (d_.year, d_.month)
        note = self.cfg.get("note")
        if note:
            d.text((CX0, CY1 + 70), note, font=font("regular", 26), fill=(150, 156, 164, 255))
        return img

    def _mark(self, m):
        kind = m.get("type", "point")
        if kind == "point":
            i = resolve(self.pts, m["at"])
            x, y = self.xy(i)
            v = self.pts[i][1]
            k_img, kp = text_img(m.get("label", "").upper(), font("bold", 30), ACCENT, tracking=2)
            v_img, vp = text_img(fmt_value(v, self.cfg), font("bold", 56), WHITE)
            d_img, dp = text_img(fmt_date(self.pts[i][0]), font("regular", 30), GREY)
            bw = max(k_img.width - 2 * kp, v_img.width - 2 * vp, d_img.width - 2 * dp)
            if y - 200 >= CALLOUT_Y + 270:
                lx, ly = min(max(x - bw / 2, CX0), CX1 - bw), y - 200
                leader = (x, ly + 150, y - 18)
            else:
                # Too close to the callout area: label beside the point instead of above it.
                lx = x - bw - 40 if x > (CX0 + CX1) / 2 else x + 40
                ly, leader = y - 10, None
            t = self.time_of(i)
            els = [El(k_img, lx - kp, ly - kp, t + 0.1, slide=12), El(v_img, lx - vp, ly + 36 - vp, t + 0.15, slide=12),
                   El(d_img, lx - dp, ly + 104 - dp, t + 0.2, slide=12)]
            return {"type": "point", "x": x, "y": y, "t": t, "els": els, "leader": leader}
        a, b = resolve(self.pts, m["from"]), resolve(self.pts, m["to"])
        va, vb = self.pts[a][1], self.pts[b][1]
        pct = (vb / va - 1) * 100
        color = RED if pct < 0 else GREEN
        sign = "−" if pct < 0 else "+"
        val = f"{sign}{abs(pct):,.0f}%"
        t = max(self.time_of(b), self.rev_t0 + self.rev_d) + 0.1
        if m.get("cue"):
            t = max(t, self.cue_time(m["cue"], t))
        big, bp = text_img(val, font("condensed_black", 190), color)
        lab, lp = text_img(m.get("label", ""), font("medium", 46), WHITE)
        els = [El(big, MARGIN_X - bp, CALLOUT_Y - bp, t, slide=18, fade=0.22),
               El(lab, MARGIN_X - lp, CALLOUT_Y + 200 - lp, t + 0.15, slide=12)]
        return {"type": "change", "a": a, "b": b, "color": color, "t": t, "els": els, "pct": pct}

    # --- per frame ---
    def _alphas(self, t):
        out = 1.0
        if t > self.frames / FPS - 0.2:
            out = 1 - ease_out((t - (self.frames / FPS - 0.2)) / 0.2)
        base = 1.0 if self.cont_in else ease_out(t / 0.3)
        if not self.cont_out:
            base *= out
        return base, out

    def frame_state(self, f):
        t = f / FPS
        base, out = self._alphas(t)
        marks = []
        for m in self.marks:
            keep = out * (1 - ease_out((t - m["t_out"]) / 0.2) if "t_out" in m else 1)
            marks.append(tuple(round(e.alpha(t) * keep, 2) for e in m["els"])
                         + (round(ease_out((t - m["t"]) / 0.25) * keep, 2),))
        marks = tuple(marks)
        return round(self.reveal(t), 3), round(base, 2), marks

    def draw(self, canvas, f):
        r, base_a, marks = self.frame_state(f)
        if base_a <= 0:
            return
        canvas.alpha_composite(fade(self.base, base_a))
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        idx = [float(i) for i in range(int(r) + 1)] + ([r] if r != int(r) else [])
        pts = [self.xy(i) for i in idx]
        if len(pts) > 1:
            d.polygon(pts + [(pts[-1][0], CY1), (pts[0][0], CY1)], fill=ACCENT + (46,))
            for m, ma in zip(self.marks, marks):
                if m["type"] == "change" and ma[-1] > 0:
                    seg = [self.xy(float(i)) for i in range(m["a"], min(m["b"], int(r)) + 1)]
                    if len(seg) > 1:
                        d.line(seg, fill=m["color"] + (int(255 * ma[-1]),), width=12, joint="curve")
            d.line(pts, fill=ACCENT + (255,), width=6, joint="curve")
        hx, hy = pts[-1]
        glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((hx - 26, hy - 26, hx + 26, hy + 26), fill=ACCENT + (150,))
        layer = Image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(10)), layer)
        d = ImageDraw.Draw(layer)
        d.ellipse((hx - 11, hy - 11, hx + 11, hy + 11), fill=WHITE + (255,), outline=ACCENT + (255,), width=4)
        for m, ma in zip(self.marks, marks):
            if m["type"] == "point" and ma[-1] > 0:
                if m["leader"]:
                    x, y0, y1 = m["leader"]
                    d.line((x, y0, x, y1), fill=(255, 255, 255, int(160 * ma[-1])), width=2)
                rr = 9 + 5 * (1 - ma[-1])
                d.ellipse((m["x"] - rr, m["y"] - rr, m["x"] + rr, m["y"] + rr), fill=WHITE + (int(255 * ma[-1]),))
        canvas.alpha_composite(fade(layer, base_a))
        t = f / FPS
        for e in self.els:
            e.draw(canvas, e.alpha(t) * base_a)
        for m, ma in zip(self.marks, marks):
            for e, a in zip(m["els"], ma[:-1]):
                e.draw(canvas, a)
