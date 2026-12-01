"""News chrome for the daily editions: what makes a briefing read as a news bulletin, sound off.

    row 1  [MORNING BRIEF][TUE, DEC 2]                         [2 OF 4]   edition bug, date stamp, story counter
    row 2  [| Egg recall widens to 12 states ]                            the current story's headline strap

Both rows sit at the top of the safe area (design.NEWS_*); the news themes move card headers below them.
The rail is up for the whole video; the strap wipes in with an accent bar when a story starts (the bumper
between stories) and wipes out when the story ends. story["edition"] carries the label, the date line and
one strap per story; each beat's "story" says which story it belongs to (0 = the open and the close).
"""
from PIL import Image, ImageDraw

from ..core import ease_out, font, role
from ..design import (ACCENT, BG, ENTER, EXIT, MARGIN_X, MIN_TEXT, NEWS_RAIL_Y, NEWS_ROW_H, NEWS_STRAP_EDGE,
                      NEWS_STRAP_H, NEWS_STRAP_Y, PAPER, PAPER_INK, TEXT_W, THEMES, TYPE, WHITE)
from .text import fade

PAD_X, EDGE, PANEL_A = 20, 12, 230
STRAP_SIZES = range(TYPE["strip_title"][1], MIN_TEXT - 1, -2)


def _block(text, fnt, fill, ink, height, pad=PAD_X):
    img = Image.new("RGBA", (int(fnt.getlength(text)) + 2 * pad, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, img.width - 1, height - 1), fill=fill)
    d.text((pad, height // 2), text, font=fnt, fill=ink + (255,), anchor="lm")
    return img


def rail(label, dateline):
    """Row 1, left: the edition bug (accent) joined to the date stamp (dark panel)."""
    fnt, _ = role("kicker")
    bug = _block(label.upper(), fnt, ACCENT + (255,), BG, NEWS_ROW_H)
    if not dateline:
        return bug
    date = _block(dateline.upper(), fnt, BG + (PANEL_A,), WHITE, NEWS_ROW_H)
    out = Image.new("RGBA", (bug.width + date.width, NEWS_ROW_H), (0, 0, 0, 0))
    out.alpha_composite(bug)
    out.alpha_composite(date, (bug.width, 0))
    return out


def counter(n, total):
    fnt, _ = role("kicker")
    return _block(f"{n} OF {total}", fnt, BG + (PANEL_A,), ACCENT, NEWS_ROW_H)


def fit_strap(text, max_w=TEXT_W - EDGE - 2 * PAD_X):
    """(font, text) for a one-line strap: the largest size that fits, else the floor size cut at a word."""
    for size in STRAP_SIZES:
        fnt = font(TYPE["strip_title"][0], size)
        if fnt.getlength(text) <= max_w:
            return fnt, text
    words = text.split()
    while len(words) > 1 and fnt.getlength(" ".join(words) + "...") > max_w:
        words.pop()
    return fnt, " ".join(words).rstrip(",;:") + "..."


def strap(text):
    fnt, text = fit_strap(text)
    body = _block(text, fnt, PAPER + (255,), PAPER_INK, NEWS_STRAP_H)
    out = Image.new("RGBA", (EDGE + body.width, NEWS_STRAP_H), NEWS_STRAP_EDGE + (255,))
    out.alpha_composite(body, (EDGE, 0))
    return out


class NewsChrome:
    """The chrome for one beat; drawn by compose/audit like the other strips (state(t) then draw)."""

    def __init__(self, rail_img, beat, frames, fps, opens=False, story_in=False, story_out=False,
                 strap_img=None, counter_img=None):
        self.rail, self.strap, self.counter = rail_img, strap_img, counter_img
        self.duration = frames / fps
        self.opens, self.story_in, self.story_out = opens, story_in, story_out
        self.story = beat.get("story", 0)

    def state(self, t):
        """(rail reveal, strap reveal, counter opacity), each 0-1 and rounded so still frames are reused."""
        rail = ease_out((t - 0.15) / ENTER) if self.opens else 1.0
        strap = 0.0
        if self.strap is not None:
            strap = ease_out((t - 0.1) / (ENTER + 0.15)) if self.story_in else 1.0
            if self.story_out:
                strap = min(strap, 1 - ease_out((t - (self.duration - EXIT - 0.05)) / EXIT))
        count = strap if self.counter is not None else 0.0
        return round(rail, 2), round(max(0.0, strap), 2), round(max(0.0, count), 2)

    def draw(self, canvas, st):
        if not st:
            return
        rail, strap, count = st
        if rail > 0:
            canvas.alpha_composite(fade(self.rail, rail), (MARGIN_X - int((1 - rail) * 40), NEWS_RAIL_Y))
        if strap > 0:
            # The bumper: the accent edge sweeps across first, the strap is revealed behind it.
            shown = max(EDGE, int(self.strap.width * strap))
            canvas.alpha_composite(self.strap.crop((0, 0, shown, NEWS_STRAP_H)), (MARGIN_X, NEWS_STRAP_Y))
            if strap < 1:
                bar = Image.new("RGBA", (EDGE, NEWS_STRAP_H), NEWS_STRAP_EDGE + (255,))
                canvas.alpha_composite(bar, (MARGIN_X + shown - EDGE, NEWS_STRAP_Y))
        if count > 0:
            canvas.alpha_composite(fade(self.counter, count), (MARGIN_X + TEXT_W - self.counter.width, NEWS_RAIL_Y))


def chrome(story, frames, fps):
    """One NewsChrome per beat for an edition story in a news theme (which keeps card headers below the
    chrome); [] for any other story."""
    edition = story.get("edition") or {}
    if not edition.get("label") or story.get("theme") not in THEMES:
        return []
    beats, straps = story["beats"], list(edition.get("stories") or [])
    total = sum(1 for s in straps if s)
    rail_img = rail(edition["label"], edition.get("dateline", ""))
    strap_imgs, counter_imgs, out = {}, {}, []
    for i, (b, n_frames) in enumerate(zip(beats, frames)):
        n = int(b.get("story") or 0)
        text = straps[n - 1] if 0 < n <= len(straps) else ""
        if text and n not in strap_imgs:
            strap_imgs[n] = strap(text)
            counter_imgs[n] = counter(n, total) if total > 1 else None
        prev = int(beats[i - 1].get("story") or 0) if i else 0
        nxt = int(beats[i + 1].get("story") or 0) if i + 1 < len(beats) else 0
        out.append(NewsChrome(rail_img, b, n_frames, fps, opens=i == 0, story_in=bool(text) and prev != n,
                              story_out=bool(text) and nxt != n, strap_img=strap_imgs.get(n) if text else None,
                              counter_img=counter_imgs.get(n) if text else None))
    return out
