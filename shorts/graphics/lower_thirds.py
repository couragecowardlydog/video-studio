"""Lower thirds for source attribution: slide in/out with optional subtext."""
import re

from PIL import Image, ImageDraw

from ..core import CAPTION_Y, FPS, H, W, ease_out, font
from .text import fade, text_img


class LowerThirds:
    """Lower thirds from story layers (source attribution with timing and animations)."""
    
    def __init__(self, lt_data, beat_start_frame):
        """Initialize with lower third metadata from layers.
        
        Args:
            lt_data: dict with text, subtext, at_second, duration, animation, exit_animation
            beat_start_frame: frame number when beat starts
        """
        self.text = lt_data.get("text", "")
        self.subtext = lt_data.get("subtext", "")
        self.at_second = lt_data.get("at_second", 0.0)
        self.duration = lt_data.get("duration", 4.0)
        self.animation_in = lt_data.get("animation", "slide_in_left_300ms")
        self.animation_out = lt_data.get("exit_animation", "slide_out_left_300ms")
        self.beat_start_frame = beat_start_frame
        self.beat_start_second = beat_start_frame / FPS
        
        # Extract animation durations
        self.slide_in_duration = self._extract_duration(self.animation_in)
        self.slide_out_duration = self._extract_duration(self.animation_out)
        
        # Render the lower third
        self.fnt_primary = font("bold", 20)
        self.fnt_secondary = font("regular", 14)
        self._render_lower_third()
        self._cache = {}
    
    @staticmethod
    def _extract_duration(animation_name):
        """Extract duration from animation name like 'slide_in_left_300ms'."""
        match = re.search(r'(\d+)ms', animation_name)
        if match:
            return float(match.group(1)) / 1000.0
        return 0.3  # default to 300ms
    
    def _render_lower_third(self):
        """Render lower third to image."""
        # Measure text
        primary_width = int(self.fnt_primary.getlength(self.text))
        secondary_width = int(self.fnt_secondary.getlength(self.subtext)) if self.subtext else 0
        
        # Create card with margin
        margin = 20
        card_width = int(max(primary_width, secondary_width) + 2 * margin)
        card_height = 70 if self.subtext else 50
        
        # Create image
        self.card = Image.new("RGBA", (card_width, card_height), (0, 0, 0, 0))
        d = ImageDraw.Draw(self.card)
        
        # Draw background (semi-transparent)
        d.rectangle((0, 0, card_width, card_height), fill=(0, 0, 0, 153))  # 60% opaque
        
        # Draw primary text
        x = margin
        y = 10
        d.text((x, y), self.text, font=self.fnt_primary, fill=(255, 255, 255, 255))
        
        # Draw secondary text (subtext)
        if self.subtext:
            y = 42
            d.text((x, y), self.subtext, font=self.fnt_secondary, fill=(180, 180, 180, 255))
        
        self.width = card_width
        self.height = card_height
    
    def state(self, t):
        """Get lower third state at time t (seconds since beat start).
        
        Returns:
            (opacity, x_offset_pct) tuple or None
        """
        # t is in seconds from beat start
        lt_start = self.at_second
        lt_end = self.at_second + self.duration
        
        if t < lt_start or t > lt_end:
            return None
        
        # Calculate slide-in
        slide_in_end = lt_start + self.slide_in_duration
        if t <= slide_in_end:
            # Slide in from left (x goes from -100% to 0%)
            progress = (t - lt_start) / self.slide_in_duration
            x_offset = -100 + (100 * ease_out(progress))
            opacity = ease_out(progress)
            return opacity, x_offset
        
        # Calculate slide-out
        slide_out_start = lt_end - self.slide_out_duration
        if t >= slide_out_start:
            # Slide out to left (x goes from 0% to -100%)
            progress = (t - slide_out_start) / self.slide_out_duration
            x_offset = -100 * ease_out(progress)
            opacity = 1.0 - ease_out(progress)
            return opacity, x_offset
        
        # Full opacity in between, x at 0% (normal position)
        return 1.0, 0.0
    
    def draw(self, canvas, st):
        """Draw lower third on canvas."""
        if st is None:
            return
        
        opacity, x_offset_pct = st
        if opacity <= 0:
            return
        
        # Apply fade
        faded = fade(self.card, opacity)
        
        # Position at bottom-right
        # Base position: bottom-right corner with margin
        base_x = W - self.width - 20
        base_y = H - self.height - 20
        
        # Apply horizontal slide offset
        slide_pixels = int(self.width * x_offset_pct / 100.0)
        final_x = base_x + slide_pixels
        
        canvas.alpha_composite(faded, (final_x, base_y))
