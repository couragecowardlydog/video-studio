"""Card layouts for footage beats: hook, title, text (chapter kicker), stat, headline, end."""
from PIL import Image, ImageDraw, ImageFilter

from ..core import ACCENT, FPS, HIGHLIGHT, MARGIN_X, TEXT_W, W, WHITE, ease_out, font, norm_word
from ..timeline import find_phrase
from .text import El, accent_bar, fade, gradient, kicker_el, lines_els, parse_stat, source_el, text_img, wrap

_SCRIMS = {}


def scrim(kind):
    if kind not in _SCRIMS:
        _SCRIMS[kind] = gradient(kind)
    return _SCRIMS[kind]


class BeatGraphics:
    def __init__(self, beat, frames, tokens, t0, captions_on):
        """tokens: this beat's VO words (absolute seconds); t0: beat start in seconds."""
        self.beat, self.frames, self.els, self.counter, self.events = beat, frames, [], None, []
        self.tokens = [{**t, "s": t["s"] - t0, "e": t["e"] - t0} for t in tokens]
        self.headline = None
        kind = beat["kind"]
        self.dim = scrim({"text": "top", "headline": "captions"}.get(kind, "center"))
        if captions_on and kind == "stat":
            self.dim = scrim("center")
        getattr(self, f"layout_{kind}")(beat)

    def word_time(self, phrase, default):
        hit = find_phrase(self.tokens, phrase)
        if hit:
            return self.tokens[hit[0]]["s"]
        if self.tokens and phrase in (self.beat.get("highlight_cue"), self.beat.get("value_cue"),
                                      self.beat.get("cta_cue")):
            raise SystemExit(f"Visual cue {phrase!r} not found in this beat's narration")
        return default

    def layout_hook(self, b):
        fnt = font("bold", 86)
        words = b["text"].split()
        lines = wrap(b["text"], fnt, TEXT_W)
        lh = 104
        y0 = 860 - len(lines) * lh // 2
        step = min(0.11, 1.1 / max(1, len(words)))
        spoken = [t["s"] for t in self.tokens] if len(self.tokens) == len(words) else None
        idx = 0
        for li, line in enumerate(lines):
            x = MARGIN_X
            for word in line.split():
                img, pad = text_img(word, fnt, WHITE)
                t_in = max(0.0, spoken[idx] - 0.06) if spoken else 0.1 + idx * step
                self.els.append(El(img, x - pad, y0 + li * lh - pad, t_in, slide=14, fade=0.18))
                x += fnt.getlength(word + " ")
                idx += 1

    def layout_title(self, b):
        self.els += [accent_bar(MARGIN_X, 720, 96, 8, 0.15), kicker_el(b.get("kicker", ""), MARGIN_X, 760, 0.25)]
        fnt = font("bold", 108)
        self.els += lines_els(wrap(b["text"], fnt, TEXT_W), fnt, WHITE, MARGIN_X, 820, 118, 0.4)

    def layout_text(self, b):
        """Chapter marker only: the captions carry the words."""
        top = 250
        self.els += [accent_bar(MARGIN_X, top, 8, 92 if b.get("source") else 44, 0.15),
                     kicker_el(b.get("kicker", ""), MARGIN_X + 28, top + 2, 0.2)]
        if b.get("source"):
            self.els.append(source_el(b["source"], MARGIN_X + 28, top + 52, 0.4))

    def layout_stat(self, b):
        top = 600
        t0, duration = 0.25, 0.9
        if self.tokens and b.get("value_cue"):
            self.word_time(b["value_cue"], None)
            i, n = find_phrase(self.tokens, b["value_cue"])
            t0 = max(0.0, self.tokens[i]["s"] - 0.08)
            duration = max(0.05, self.tokens[i + n - 1]["e"] - t0)
        self.els += [accent_bar(MARGIN_X, top, 96, 8, 0.1), kicker_el(b.get("kicker", ""), MARGIN_X, top + 34, 0.15)]
        self.counter = {"stat": parse_stat(b["value"]), "raw": b["value"], "font": font("condensed_black", 230),
                        "x": MARGIN_X, "y": top + 80, "t0": t0, "dur": duration}
        self.events.append((t0 + duration, "hit"))
        lab = font("medium", 54)
        lines = wrap(b.get("label", ""), lab, TEXT_W)
        self.els += lines_els(lines, lab, WHITE, MARGIN_X, top + 360, 66, 0.55)
        if b.get("source"):
            self.els.append(source_el(b["source"], MARGIN_X, top + 380 + len(lines) * 66, 0.9))

    def layout_headline(self, b):
        """A news headline card over blurred footage; the key phrase is highlighted as it is spoken."""
        pad_x, card_w = 48, W - 2 * 60
        src_f, date_f, head_f = font("bold", 40), font("regular", 32), font("serif", 66)
        lines = wrap(b["text"], head_f, card_w - 2 * pad_x)
        lh = 86
        card_h = 150 + len(lines) * lh + 50
        card = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((0, 0, card_w - 1, card_h - 1), 22, fill=(250, 250, 247, 255))
        d.text((pad_x, 46), b["source"].upper(), font=src_f, fill=(20, 20, 20, 255))
        if b.get("date"):
            sw = src_f.getlength(b["source"].upper())
            d.text((pad_x + sw + 24, 52), f"·  {b['date']}", font=date_f, fill=(110, 110, 110, 255))
        d.line((pad_x, 116, card_w - pad_x, 116), fill=(215, 215, 210, 255), width=2)
        # Word boxes for the highlighter sweep.
        boxes, y = [], 140
        asc, desc = head_f.getmetrics()
        for line in lines:
            x = pad_x
            for word in line.split():
                wd = head_f.getlength(word)
                boxes.append((norm_word(word), x, y, wd, asc + desc))
                x += wd + head_f.getlength(" ")
            y += lh
        text_layer = Image.new("RGBA", card.size, (0, 0, 0, 0))
        td = ImageDraw.Draw(text_layer)
        for li, line in enumerate(lines):
            td.text((pad_x, 140 + li * lh), line, font=head_f, fill=(17, 17, 17, 255))
        shadow = Image.new("RGBA", (card_w + 80, card_h + 80), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle((40, 50, card_w + 40, card_h + 50), 22, fill=(0, 0, 0, 150))
        shadow = shadow.filter(ImageFilter.GaussianBlur(18))

        hl = b.get("highlight")
        span = []
        if hl:
            want = [norm_word(w) for w in hl.split() if norm_word(w)]
            names = [bx[0] for bx in boxes]
            for i in range(len(names) - len(want) + 1):
                if names[i:i + len(want)] == want:
                    span = boxes[i:i + len(want)]
                    break
        t_hl = self.word_time(b.get("highlight_cue") or hl or "", 1.0) if hl else None
        top = 560
        self.headline = {"card": card, "text": text_layer, "shadow": shadow, "x": 60, "y": top,
                         "span": span, "t_hl": t_hl, "t_in": 0.15}
        if b.get("kicker"):
            self.els += [accent_bar(MARGIN_X, top - 100, 96, 8, 0.1), kicker_el(b["kicker"], MARGIN_X, top - 70, 0.15)]

    def layout_end(self, b):
        fnt = font("bold", 92)
        lines = wrap(b["text"], fnt, TEXT_W)
        y0 = 800 - len(lines) * 108 // 2
        self.els += lines_els(lines, fnt, WHITE, MARGIN_X, y0, 108, 0.3, stagger=0.25, center=True)
        if b.get("cta"):
            img, pad = text_img(b["cta"], font("medium", 46), ACCENT)
            t = self.word_time(b["cta_cue"], 1.2) if b.get("cta_cue") else 1.2
            self.els.append(El(img, (W - img.width) // 2, y0 + len(lines) * 108 + 50 - pad, t))

    # --- per frame ---
    def _out(self, f):
        return 1 - ease_out((f - (self.frames - 6)) / 6) if f > self.frames - 6 else 1.0

    def frame_state(self, f):
        t = f / FPS
        out_a = self._out(f)
        dim_a = round(ease_out(t / 0.35) * out_a, 2)
        els = tuple(round(e.alpha(t) * out_a, 2) for e in self.els)
        cnt = None
        if self.counter:
            c = self.counter
            cnt = (round(ease_out((t - c["t0"]) / c["dur"]), 3), round(ease_out((t - c["t0"]) / 0.25) * out_a, 2))
        hd = None
        if self.headline:
            h = self.headline
            hl = round(ease_out((t - h["t_hl"]) / 0.35), 2) if h["t_hl"] is not None else 0
            hd = (round(ease_out((t - h["t_in"]) / 0.4) * out_a, 2), hl)
        return dim_a, els, cnt, hd

    def counter_img(self, t):
        c = self.counter
        if c["stat"] is None:
            return text_img(c["raw"], c["font"], WHITE)
        pre, target, suf, dec, commas = c["stat"]
        v = target * ease_out((t - c["t0"]) / c["dur"])
        return text_img(f"{pre}{v:,.{dec}f}{suf}" if commas else f"{pre}{v:.{dec}f}{suf}", c["font"], WHITE)

    def _headline_img(self, hl):
        h = self.headline
        card = h["card"].copy()
        if hl > 0 and h["span"]:
            d = ImageDraw.Draw(card)
            total = sum(bx[3] for bx in h["span"])
            left = total * hl
            for _, x, y, wd, ht in h["span"]:
                if left <= 0:
                    break
                d.rectangle((x - 6, y + 4, x + min(wd, left) + 6, y + ht + 2), fill=HIGHLIGHT + (255,))
                left -= wd
        card.alpha_composite(h["text"])
        return card

    def draw(self, canvas, f):
        dim_a, alphas, cnt, hd = self.frame_state(f)
        if dim_a > 0:
            canvas.alpha_composite(fade(self.dim, dim_a))
        if hd and hd[0] > 0:
            h, a = self.headline, hd[0]
            dy = int(40 * (1 - a))
            canvas.alpha_composite(fade(h["shadow"], a), (h["x"] - 40, h["y"] - 40 + dy))
            canvas.alpha_composite(fade(self._headline_img(hd[1]), a), (h["x"], h["y"] + dy))
        for e, a in zip(self.els, alphas):
            e.draw(canvas, a)
        if cnt and cnt[1] > 0:
            img, pad = self.counter_img(f / FPS)
            canvas.alpha_composite(fade(img, cnt[1]), (self.counter["x"] - pad, self.counter["y"] - pad))


class DataCardsGraphics:
    """Animated data cards from story layers (counter_up, counter_down with color coding)."""
    
    def __init__(self, card_data, beat_start_frame):
        """Initialize with data card metadata from layers.
        
        Args:
            card_data: dict with primary, secondary, animation, color, at_second
            beat_start_frame: frame number when beat starts
        """
        self.primary = card_data.get("primary", "")
        self.secondary = card_data.get("secondary", "")
        self.animation = card_data.get("animation", "pop_in_1s")
        self.color = card_data.get("color", "blue")
        self.at_second = card_data.get("at_second", 0.0)
        self.beat_start_frame = beat_start_frame
        self.beat_start_second = beat_start_frame / FPS
        
        # Color mapping
        self.color_map = {
            "red": (255, 68, 68),      # #FF4444
            "green": (68, 255, 68),    # #44FF44
            "blue": (68, 68, 255),     # #4444FF
            "yellow": (255, 255, 68),  # #FFFF44
        }
        self.color_rgb = self.color_map.get(self.color, (68, 68, 255))
        
        # Extract animation duration
        self.animation_duration = self._extract_duration(self.animation)
        
        self._cache = {}
    
    @staticmethod
    def _extract_duration(animation_name):
        """Extract duration from animation name like 'counter_up_2s'."""
        import re
        match = re.search(r'(\\d+)s', animation_name)
        if match:
            return float(match.group(1))
        return 1.0  # default to 1 second
    
    def _render_card(self, value_text):
        """Render data card to image."""
        # Create card image
        from PIL import Image, ImageDraw
        
        primary_font = font("bold", 72)
        secondary_font = font("regular", 24)
        
        # Measure text
        primary_width = primary_font.getlength(value_text)
        secondary_width = secondary_font.getlength(self.secondary) if self.secondary else 0
        
        card_width = max(primary_width, secondary_width) + 60
        card_height = 160 if self.secondary else 100
        
        # Create card image
        img = Image.new("RGBA", (card_width, card_height), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        
        # Draw background (semi-transparent)
        d.rounded_rectangle((5, 5, card_width - 5, card_height - 5), 10, 
                           fill=(40, 40, 40, 200))
        
        # Draw primary value
        x = (card_width - primary_width) / 2
        d.text((x, 20), value_text, font=primary_font, fill=self.color_rgb + (255,))
        
        # Draw secondary label
        if self.secondary:
            x = (card_width - secondary_width) / 2
            d.text((x, 110), self.secondary, font=secondary_font, fill=(200, 200, 200, 255))
        
        return img
    
    def state(self, t):
        """Get card state at time t (seconds since beat start).
        
        Returns:
            (opacity, animated_value) tuple or None
        """
        # t is in seconds from beat start
        card_start = self.at_second
        card_end = self.at_second + self.animation_duration
        
        if t < card_start or t > card_end:
            return None
        
        # Calculate animation progress (0.0 to 1.0)
        progress = (t - card_start) / self.animation_duration
        progress = min(1.0, max(0.0, progress))
        
        # Apply easing
        progress_eased = ease_out(progress)
        
        # Extract numeric value from primary
        import re
        numbers = re.findall(r'\d+\.?\d*', self.primary)
        if numbers:
            max_value = float(numbers[-1])
            animated_value = max_value * progress_eased
        else:
            animated_value = None
        
        return progress_eased, animated_value
    
    def draw(self, canvas, st):
        """Draw data card on canvas."""
        if st is None:
            return
        
        opacity, animated_value = st
        if opacity <= 0:
            return
        
        # Render card with animated value
        if animated_value is not None:
            # Build animated value text by replacing numbers in primary
            import re
            value_text = self.primary
            # Replace the last number with animated value
            # This is simplified; more complex handling could preserve formatting
            pass
        else:
            value_text = self.primary
        
        img = self._render_card(value_text)
        
        # Apply fade and position on canvas
        # Position: center-bottom for typical data card placement
        x = (W - img.width) // 2
        y = H - img.height - 100
        
        from .text import fade
        canvas.alpha_composite(fade(img, opacity), (x, y))
