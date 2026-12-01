"""Design tokens for 9:16 reels: the single source for safe areas, type scale, colour, motion and scrims.

Rules this encodes (research and rationale in docs/DESIGN.md):
  * Nothing the viewer must read goes outside SAFE_BOX (Meta Reels: 14% top, 35% bottom, 6% sides;
    TikTok's button rail needs ~140px on the right, so running text stays inside TEXT_W).
  * Three text classes only: hook/headline (biggest), labels (about half), captions (consistent position).
  * Two typefaces (heavy sans + a serif for quoted headlines), one accent, one emphasis colour.
  * Every text colour is checked against its backing for >= 4.5:1 contrast (see contrast()).
  * Entrances are animated, existence is not; text stays up >= 0.3s per word.

A theme (SHORTS_THEME, set from story["theme"] before this module loads) swaps tokens for a whole render;
the news themes give the daily editions their broadcast look (see THEMES at the end).
"""
import os

W, H, FPS = 1080, 1920, 30

# --- safe area -----------------------------------------------------------------------------------
SAFE_TOP, SAFE_BOTTOM = 269, 1248
SAFE_LEFT, SAFE_RIGHT = 65, W - 65
SAFE_BOX = (SAFE_LEFT, SAFE_TOP, SAFE_RIGHT, SAFE_BOTTOM)
MARGIN_X = 72                 # left edge of text
TEXT_W = 860                  # running text stays left of the right-hand button rail
CAPTION_Y = 1130              # centre line of captions: bottom of a two-line caption lands inside SAFE_BOTTOM
CAPTION_POSITIONS = {"lower_safe_band": CAPTION_Y}
HEADER_Y = SAFE_TOP + 20      # first line of any header (kicker chip, host strip)

# --- colour ----------------------------------------------------------------------------------------
BG = (11, 15, 20)
WHITE = INK = (255, 255, 255)
GREY = INK_DIM = (208, 214, 222)
ACCENT = (0, 176, 240)        # DW-like cyan; text on an accent surface is always BG
HIGHLIGHT = (255, 214, 10)    # the one emphasis colour
RED = (235, 64, 52)
GREEN = (46, 204, 113)
PAPER = (250, 250, 247)       # news-card surface
PAPER_INK = (17, 17, 17)

# --- type scale: role -> (face, size, line height); nothing below MIN_TEXT --------------------------
MIN_TEXT = 30
TYPE = {
    "hook":        ("bold", 104, 120),
    "title":       ("bold", 108, 120),
    "end":         ("bold", 96, 112),
    "cta":         ("medium", 52, 64),
    "headline":    ("serif", 66, 86),       # quoted/news headline on a paper card
    "stat":        ("condensed_black", 260, 260),
    "stat_label":  ("medium", 54, 66),
    "qualifier":   ("bold", 44, 54),        # "MORE THAN" above a figure
    "label":       ("medium", 46, 58),
    "caption":     ("bold", 72, 88),
    "kicker":      ("bold", 34, 40),
    "meta":        ("medium", 32, 42),      # source lines, footnotes
    "strip_title": ("bold", 40, 48),
    "strip_sub":   ("medium", 32, 42),
    "axis":        ("regular", 30, 36),
}
KICKER_TRACKING = 3
STAT_MIN = 120

# --- motion --------------------------------------------------------------------------------------
ENTER, EXIT, STAGGER = 0.3, 0.2, 0.12
CAPTION_FADE = 0.08
MIN_WORD_S = 0.3              # on-screen text needs at least this long per word to be read

# --- editorial sections ---------------------------------------------------------------------------
SECTIONS = ("hook", "context", "evidence", "rehook", "turn", "payoff", "ending")
SECTION_PURPOSES = {
    "hook": "hook",
    "setup": "context",
    "stakes": "context",
    "evidence": "evidence",
    "escalation": "evidence",
    "rehook": "rehook",
    "turn": "turn",
    "payoff": "payoff",
    "takeaway": "payoff",
    "question": "ending",
}
SECTION_STYLES = {
    "hook": {"component": "hook", "transition": "hard_cut", "sfx": None, "captions": "standard",
             "caption_policy": "avoid_collision", "caption_position": "lower_safe_band"},
    "context": {"component": "context", "transition": "cut", "sfx": None, "captions": "standard",
                "caption_policy": "avoid_collision", "caption_position": "lower_safe_band"},
    "evidence": {"component": "explanation", "transition": "cut", "sfx": None, "captions": "standard",
                 "caption_policy": "avoid_collision", "caption_position": "lower_safe_band"},
    "rehook": {"component": "rehook", "transition": "pattern_interrupt", "sfx": "whoosh",
               "captions": "standard", "caption_policy": "avoid_collision",
               "caption_position": "lower_safe_band"},
    "turn": {"component": "turn", "transition": "emphasis_cut", "sfx": "hit", "captions": "standard",
             "caption_policy": "avoid_collision", "caption_position": "lower_safe_band"},
    "payoff": {"component": "recap", "transition": "cut", "sfx": None, "captions": "standard",
               "caption_policy": "avoid_collision", "caption_position": "lower_safe_band"},
    "ending": {"component": "end_card", "transition": "loop", "sfx": None, "captions": "standard",
               "caption_policy": "avoid_collision", "caption_position": "lower_safe_band"},
}


def section_for(purpose="", beat=None, index=0, total=1):
    """Resolve an editorial purpose to a canonical section, with a deterministic legacy fallback."""
    mapped = SECTION_PURPOSES.get(str(purpose).strip().lower())
    if mapped:
        return mapped
    beat = beat or {}
    explicit = beat.get("section")
    if explicit in SECTIONS:
        return explicit
    purpose = beat.get("purpose")
    if purpose in SECTION_PURPOSES:
        return SECTION_PURPOSES[purpose]
    if beat.get("turn"):
        return "turn"
    kind = beat.get("kind")
    if kind == "end" or index == total - 1:
        return "ending"
    if kind == "hook" or index == 0:
        return "hook"
    if kind in ("title", "headline"):
        return "context"
    return "evidence"


def read_time(text):
    return max(1.5, 0.3 * len(str(text).split()) + 0.4)


# --- scrims: (y, alpha 0-255) stops, eased between; keeps white text readable on any footage ------
SCRIMS = {
    "top":      [(0, 150), (520, 0), (900, 0), (1160, 150), (H, 185)],
    "captions": [(0, 40), (500, 0), (900, 0), (1160, 150), (H, 185)],
    "center":   [(0, 120), (480, 165), (1060, 165), (H, 140)],
}


def contrast(fg, bg):
    """WCAG contrast ratio between two RGB colours (4.5 for body text, 3 for large text)."""
    def lum(c):
        r, g, b = [(v / 255) / 12.92 if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4 for v in c[:3]]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    hi, lo = sorted((lum(fg), lum(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# --- news chrome (daily editions): an edition rail and a story strap across the top of the safe area -
NEWS_RAIL_Y = SAFE_TOP + 12             # row 1: edition bug + date stamp, story counter on the right
NEWS_ROW_H = 54
NEWS_STRAP_Y = NEWS_RAIL_Y + NEWS_ROW_H + 10   # row 2: the current story's headline strap (chyron)
NEWS_STRAP_H = 60
NEWS_BOTTOM = NEWS_STRAP_Y + NEWS_STRAP_H
NEWS_STRAP_EDGE = ACCENT

# --- themes: token overrides for a whole render ---------------------------------------------------
# news_morning: sunrise amber on deep navy, cream paper - warm, brisk, "your day ahead".
# news_night:   cool blue on near-black navy, a red strap edge - calmer, "what changed today".
# Both reserve the top of the safe area for the news chrome, so card headers start below it.
THEMES = {
    "news_morning": {"BG": (14, 27, 51), "ACCENT": (255, 166, 77), "HIGHLIGHT": (255, 221, 87),
                     "RED": (229, 57, 53), "PAPER": (255, 249, 239), "PAPER_INK": (20, 24, 33),
                     "NEWS_STRAP_EDGE": (255, 166, 77), "HEADER_Y": NEWS_BOTTOM + 36},
    "news_night": {"BG": (7, 12, 28), "ACCENT": (77, 163, 255), "HIGHLIGHT": (255, 214, 10),
                   "RED": (232, 49, 61), "PAPER": (243, 246, 251), "PAPER_INK": (12, 17, 30),
                   "NEWS_STRAP_EDGE": (232, 49, 61), "HEADER_Y": NEWS_BOTTOM + 36},
}
THEME = os.environ.get("SHORTS_THEME") or "default"
if THEME != "default" and THEME not in THEMES:
    raise SystemExit(f"Unknown design theme {THEME!r}; use one of {['default', *THEMES]}")
globals().update(THEMES.get(THEME, {}))
