"""Word-by-word captions: 2-4 word chunks, current word boxed, emphasis words highlighted."""
import re

from PIL import Image, ImageDraw

from ..core import ACCENT, BG, CAPTION_Y, FPS, HIGHLIGHT, TEXT_W, W, WHITE, ease_out, role
from ..design import CAPTION_FADE
from .text import fade, text_img, wrap

MAX_WORDS = 3
STROKE = 4


def _display(tok):
    t = tok.replace("…", "").rstrip(".,;:")
    return t.strip(".") if t.strip(".") else ""


def chunks(tokens):
    """Group tokens into short caption chunks, breaking on punctuation and pauses."""
    out, cur = [], []
    for i, tok in enumerate(tokens):
        if not _display(tok["text"]):
            continue
        cur.append(tok)
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        brk = (len(cur) >= MAX_WORDS or re.search(r"[.,;:?!…]$", tok["text"])
               or (nxt is not None and nxt["s"] - tok["e"] > 0.3))
        if brk or nxt is None:
            out.append(cur)
            cur = []
    # Merge a lone trailing word into the previous chunk when there is room.
    merged = []
    for c in out:
        if merged and len(c) == 1 and len(merged[-1]) < MAX_WORDS + 1 \
                and not re.search(r"[.?!…]$", merged[-1][-1]["text"]):
            merged[-1] = merged[-1] + c
        else:
            merged.append(c)
    return merged


class Captions:
    def __init__(self, tokens, beat_start_frame, beat_frames):
        self.fnt, self.line_h = role("caption")
        self.y = CAPTION_Y
        self.t0 = beat_start_frame / FPS
        self.end = beat_frames / FPS
        self.chunks = []
        groups = chunks(tokens)
        for k, c in enumerate(groups):
            s = c[0]["s"] - self.t0 - 0.04
            nxt = groups[k + 1][0]["s"] - self.t0 - 0.04 if k + 1 < len(groups) else None
            e = min(nxt if nxt is not None else 1e9, c[-1]["e"] - self.t0 + 0.6, self.end - 0.1)
            if e <= max(0.0, s):
                raise SystemExit("Caption falls outside its beat; check narration/cut timing.")
            self.chunks.append({"s": max(0.0, s), "e": e, "words": c})
        self._cache = {}

    def state(self, t):
        for k, c in enumerate(self.chunks):
            if c["s"] <= t < c["e"]:
                active = max((i for i, w in enumerate(c["words"]) if w["s"] - self.t0 <= t + 0.02), default=0)
                a = round(min(ease_out((t - c["s"]) / CAPTION_FADE), ease_out((c["e"] - t) / CAPTION_FADE)), 2)
                return k, active, a
        return None

    def _render(self, k, active):
        words = [_display(w["text"]) for w in self.chunks[k]["words"]]
        sp = self.fnt.getlength(" ")
        widths = [self.fnt.getlength(w) for w in words]
        lines, cur, cw = [], [], 0
        for i, w in enumerate(widths):
            if cur and cw + sp + w > TEXT_W:
                lines.append(cur)
                cur, cw = [], 0
            cw += (sp if cur else 0) + w
            cur.append(i)
        lines.append(cur)
        img = Image.new("RGBA", (W, self.line_h * len(lines) + 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        asc, _ = self.fnt.getmetrics()
        for li, idx in enumerate(lines):
            lw = sum(widths[i] for i in idx) + sp * (len(idx) - 1)
            x = (W - lw) / 2
            y = 20 + li * self.line_h
            for i in idx:
                if i == active:
                    d.rounded_rectangle((x - 14, y - 2, x + widths[i] + 14, y + asc + 18), 14, fill=ACCENT + (255,))
                x += widths[i] + sp
        text = Image.new("RGBA", img.size, (0, 0, 0, 0))
        for li, idx in enumerate(lines):
            lw = sum(widths[i] for i in idx) + sp * (len(idx) - 1)
            x = (W - lw) / 2
            for i in idx:
                em = self.chunks[k]["words"][i].get("em") and i != active
                on_chip = i == active
                w_img, pad = text_img(words[i], self.fnt, BG if on_chip else HIGHLIGHT if em else WHITE,
                                      shadow=not on_chip, shadow_strength=1.2, stroke=0 if on_chip else STROKE)
                text.alpha_composite(w_img, (int(x) - pad, 20 + li * self.line_h - pad))
                x += widths[i] + sp
        img.alpha_composite(text)
        return img

    def draw(self, canvas, st):
        if st is None:
            return
        k, active, a = st
        if (k, active) not in self._cache:
            self._cache[(k, active)] = self._render(k, active)
        img = self._cache[(k, active)]
        canvas.alpha_composite(fade(img, a), (0, self.y - img.height // 2))


class LayerCaptions:
    """Captions from story layers with 0.5s offset and fade animations."""
    
    def __init__(self, caption_data, beat_start_frame):
        """Initialize with caption metadata from layers.
        
        Args:
            caption_data: dict with text, at_second, duration, animation, exit_animation
            beat_start_frame: frame number when beat starts
        """
        self.text = caption_data.get("text", "")
        self.at_second = caption_data.get("at_second", 0.0)
        self.duration = caption_data.get("duration", 2.0)
        self.animation_in = caption_data.get("animation", "fade_in_200ms")
        self.animation_out = caption_data.get("exit_animation", "fade_out_200ms")
        self.beat_start_frame = beat_start_frame
        self.beat_start_second = beat_start_frame / FPS
        
        # Calculate fade durations from animation names
        self.fade_in_duration = self._extract_duration(self.animation_in)
        self.fade_out_duration = self._extract_duration(self.animation_out)
        
        # Render the caption text as an image
        self.fnt, self.line_h = role("caption")
        self.y = CAPTION_Y
        self._render_caption()
        self._cache = {}
    
    @staticmethod
    def _extract_duration(animation_name):
        """Extract duration from animation name like 'fade_in_200ms'."""
        import re
        match = re.search(r'(\d+)ms', animation_name)
        if match:
            return float(match.group(1)) / 1000.0
        return 0.2  # default to 200ms
    
    def _render_caption(self):
        """Render caption text to image."""
        words = self.text.split()
        lines = wrap(self.text, self.fnt, TEXT_W)
        lh = self.line_h
        img = Image.new("RGBA", (W, self.line_h * len(lines) + 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        asc, _ = self.fnt.getmetrics()
        
        text_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        y = 20
        for line in lines:
            x = (W - self.fnt.getlength(line)) / 2
            for word in line.split():
                w_img, pad = text_img(word, self.fnt, WHITE, shadow_strength=1.2, stroke=STROKE)
                text_layer.alpha_composite(w_img, (int(x) - pad, y - pad))
                x += self.fnt.getlength(word + " ")
            y += lh
        
        img.alpha_composite(text_layer)
        self.img = img
        self.height = img.height
    
    def state(self, t):
        """Get caption state at time t (seconds since beat start).
        
        Returns:
            (opacity, None) tuple or None if caption should not be shown
        """
        # t is in seconds from beat start
        # at_second is offset from beat start
        caption_start = self.at_second
        caption_end = self.at_second + self.duration
        
        if t < caption_start or t > caption_end:
            return None
        
        # Calculate fade-in
        fade_in_end = caption_start + self.fade_in_duration
        if t <= fade_in_end:
            opacity = ease_out((t - caption_start) / self.fade_in_duration)
            return opacity, None
        
        # Calculate fade-out
        fade_out_start = caption_end - self.fade_out_duration
        if t >= fade_out_start:
            opacity = ease_out((caption_end - t) / self.fade_out_duration)
            return opacity, None
        
        # Full opacity in between
        return 1.0, None
    
    def draw(self, canvas, st):
        """Draw caption on canvas."""
        if st is None:
            return
        
        opacity, _ = st
        if opacity <= 0:
            return
        
        # Apply fade by modifying alpha
        faded = fade(self.img, opacity)
        canvas.alpha_composite(faded, (0, self.y - self.height // 2))

