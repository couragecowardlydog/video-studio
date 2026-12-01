"""Presenter strip: a dark panel with an accent edge that slides in from the left, inside the safe area."""
import re

from PIL import Image, ImageDraw

from ..core import ACCENT, BG, FPS, MARGIN_X, WHITE, GREY, ease_out, role
from ..design import ENTER, EXIT, HEADER_Y
from .text import fade


class LowerThirds:
    """A title + optional subtitle strip timed within its beat (seconds from beat start)."""

    def __init__(self, lt_data, beat_start_frame, y=HEADER_Y):
        self.text = lt_data.get("text", "")
        self.subtext = lt_data.get("subtext", "")
        self.at_second = lt_data.get("at_second", 0.0)
        self.duration = lt_data.get("duration", 4.0)
        self.slide_in_duration = self._extract_duration(lt_data.get("animation", ""), ENTER)
        self.slide_out_duration = self._extract_duration(lt_data.get("exit_animation", ""), EXIT)
        self.beat_start_frame = beat_start_frame
        self.y = y
        self._render()

    @staticmethod
    def _extract_duration(animation_name, default):
        """Duration from an animation name like 'slide_in_left_300ms'."""
        match = re.search(r"(\d+)ms", animation_name or "")
        return float(match.group(1)) / 1000.0 if match else default

    def _render(self):
        title_f, title_lh = role("strip_title")
        sub_f, sub_lh = role("strip_sub")
        pad_x, pad_y, edge = 28, 18, 8
        text_w = max(title_f.getlength(self.text), sub_f.getlength(self.subtext) if self.subtext else 0)
        self.width = int(text_w + edge + 2 * pad_x)
        self.height = int(pad_y * 2 + title_lh + (sub_lh if self.subtext else 0))
        card = Image.new("RGBA", (self.width, self.height), (0, 0, 0, 0))
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((0, 0, self.width - 1, self.height - 1), 14, fill=BG + (225,))
        d.rounded_rectangle((0, 0, edge + 6, self.height - 1), 14, fill=ACCENT + (255,))
        d.rectangle((edge, 0, edge + 8, self.height - 1), fill=BG + (225,))
        x = edge + pad_x
        d.text((x, pad_y), self.text, font=title_f, fill=WHITE + (255,))
        if self.subtext:
            d.text((x, pad_y + title_lh), self.subtext, font=sub_f, fill=GREY + (255,))
        self.card = card

    def state(self, t):
        """(opacity, x offset in % of width) at t seconds into the beat, or None when hidden."""
        start, end = self.at_second, self.at_second + self.duration
        if t < start or t > end:
            return None
        if t <= start + self.slide_in_duration:
            p = ease_out((t - start) / self.slide_in_duration)
            return p, -100 + 100 * p
        if t >= end - self.slide_out_duration:
            p = ease_out((t - (end - self.slide_out_duration)) / self.slide_out_duration)
            return 1.0 - p, -100 * p
        return 1.0, 0.0

    def draw(self, canvas, st):
        if st is None:
            return
        opacity, x_offset_pct = st
        if opacity > 0:
            canvas.alpha_composite(fade(self.card, opacity),
                                   (MARGIN_X + int(self.width * x_offset_pct / 100.0), self.y))
