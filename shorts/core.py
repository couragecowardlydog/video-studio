"""Shared constants and small helpers."""
import hashlib
import json
import os
import re
import subprocess
import sys

from PIL import ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1080, 1920, 30
MARGIN_X = 72                 # left edge of text
TEXT_W = 860                  # keeps clear of the Shorts action buttons on the right
LOWER_BOTTOM = 1420           # Shorts UI starts below ~1500
CAPTION_Y = 1300              # centre line of word-by-word captions
ACCENT = (0, 176, 240)        # DW-like cyan blue
HIGHLIGHT = (255, 214, 10)    # caption emphasis
WHITE = (255, 255, 255)
GREY = (190, 196, 204)
RED = (235, 64, 52)
GREEN = (46, 204, 113)
BG = (11, 15, 20)

HELV = "/System/Library/Fonts/HelveticaNeue.ttc"
FACE = {"regular": 0, "bold": 1, "condensed_black": 9, "medium": 10, "light": 7}
SERIF = "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"

# Audio starts VO_DELAY s in; cuts land VO_LEAD s before a line; END_TAIL s after the last word.
VO_DELAY, VO_LEAD, END_TAIL = 0.25, 0.1, 2.2
GRADE = ("eq=contrast=1.07:saturation=0.86:gamma={gamma:.3f},"
         "colorbalance=rs=-0.02:bs=0.03:rh=0.01:bh=-0.01,vignette=angle=PI/5")


def log(msg):
    print(msg, flush=True)


def run(cmd):
    if cmd[0] == "ffmpeg":
        cmd = [cmd[0], "-nostdin", "-hide_banner", *cmd[1:]]
    r = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode:
        sys.exit(f"Command failed: {' '.join(cmd[:10])} ...\n{r.stderr[-3000:]}")
    return r.stdout


def probe_duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))


def key(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:12]


def font(face, size):
    if face == "serif":
        return ImageFont.truetype(SERIF, size)
    return ImageFont.truetype(HELV, size, index=FACE[face])


def clamp01(x):
    return min(max(x, 0.0), 1.0)


def ease_out(x):
    return 1 - (1 - clamp01(x)) ** 3


def ease_in_out(x):
    x = clamp01(x)
    return 3 * x * x - 2 * x * x * x


def norm_word(w):
    return re.sub(r"[^a-z0-9%]", "", w.lower())


def lufs(path_or_args, filters=""):
    args = ["-i", path_or_args] if isinstance(path_or_args, str) else path_or_args
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", *args, "-af",
                        f"{filters},ebur128" if filters else "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1])


def load_env():
    path = os.path.join(ROOT, ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def env(name):
    return os.environ.get(name) or sys.exit(f"{name} missing (.env)")
