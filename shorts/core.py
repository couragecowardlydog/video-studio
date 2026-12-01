"""Shared constants and small helpers."""
import hashlib
import json
import os
import re
import subprocess
import sys

from PIL import ImageFont

from .design import (ACCENT, BG, CAPTION_Y, FPS, GREEN, GREY, H, HIGHLIGHT, MARGIN_X, MIN_TEXT,  # noqa: F401
                     RED, TEXT_W, TYPE, W, WHITE)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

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
    path = font_file(face)
    if path != HELV:
        return ImageFont.truetype(path, size)
    return ImageFont.truetype(HELV, size, index=FACE[face])


# Where the macOS faces are missing (a Linux CI runner), the closest open fonts (apt: fonts-liberation, fonts-dejavu).
FONT_DIRS = ["/usr/share/fonts", "/usr/local/share/fonts"]
FALLBACK = {"regular": ["LiberationSans-Regular.ttf", "DejaVuSans.ttf"],
            "light": ["LiberationSans-Regular.ttf", "DejaVuSans.ttf"],
            "medium": ["LiberationSans-Regular.ttf", "DejaVuSans.ttf"],
            "bold": ["LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"],
            "condensed_black": ["LiberationSansNarrow-Bold.ttf", "DejaVuSansCondensed-Bold.ttf",
                                "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"],
            "serif": ["LiberationSerif-Bold.ttf", "DejaVuSerif-Bold.ttf"]}
_FOUND = {}


def font_file(face):
    """The font file for a face: the macOS original when present, else the first installed fallback."""
    mac = SERIF if face == "serif" else HELV
    if os.path.exists(mac):
        return mac
    if not _FOUND:
        for d in FONT_DIRS:
            for root, _, files in os.walk(d):
                for f in files:
                    _FOUND.setdefault(f, os.path.join(root, f))
    for name in FALLBACK[face]:
        if name in _FOUND:
            return _FOUND[name]
    raise OSError(f"no font for '{face}': install fonts-liberation (or fonts-dejavu)")


def role(name):
    """(font, line height) for a design-system type role."""
    face, size, line_height = TYPE[name]
    assert size >= MIN_TEXT, f"type role {name} is below the {MIN_TEXT}px legibility floor"
    return font(face, size), line_height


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
