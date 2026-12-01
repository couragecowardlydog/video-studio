import json
import os
import subprocess
import sys
import tempfile
import unittest

from shorts.design import ACCENT, BG, HIGHLIGHT, PAPER, PAPER_INK, WHITE, contrast
from shorts.graphics.audit import audit
from shorts.graphics.cards import BeatGraphics
from shorts.graphics.captions import Captions
from shorts.graphics.text import fit_stat, split_qualifier
from shorts.design import FPS, TEXT_W

FRAMES = 6 * FPS


def tokens(text, start=0.5, step=0.4):
    return [{"text": w, "s": start + i * step, "e": start + i * step + 0.3} for i, w in enumerate(text.split())]


class DesignSystemTest(unittest.TestCase):
    def test_text_colours_clear_wcag_aa_on_their_backing(self):
        for fg, bg in ((BG, ACCENT), (BG, HIGHLIGHT), (PAPER_INK, PAPER), (WHITE, BG), (ACCENT, BG)):
            self.assertGreaterEqual(contrast(fg, bg), 4.5, (fg, bg))
        self.assertLess(contrast(WHITE, ACCENT), 4.5)    # why the active caption word uses dark ink

    def test_every_card_and_caption_stays_inside_the_reels_safe_area(self):
        long_text = "A long headline that wraps across several lines of the news card"
        beats = [
            {"kind": "hook", "text": "Seven crashes on one PS5 console today", "source": "TweakTown"},
            {"kind": "headline", "text": long_text, "source": "TweakTown", "kicker": "The question", "date": "Nov 28"},
            {"kind": "text", "text": "x", "kicker": "Hardware warranty", "source": "PlayStation; Nacionale"},
            {"kind": "stat", "value": "39M+", "label": "Unique PS5 players at launch, crash totals unknown",
             "kicker": "Launch window", "source": "PlayStation.Blog"},
            {"kind": "end", "text": "Refund or hardware assessment?", "cta": "Home screen or power off?"},
        ]
        graphics, timeline = [], []
        for i, b in enumerate(beats):
            b.update(index=i, captions=True)
            toks = tokens("one two three four five six seven eight")
            graphics.append((BeatGraphics(b, FRAMES, toks, 0.0, True), Captions(toks, 0, FRAMES)))
            timeline.append({"frames": FRAMES})
        self.assertEqual(audit(graphics, timeline, beats), [])

    def test_stat_hedge_is_split_from_the_figure_and_fits_one_line(self):
        self.assertEqual(split_qualifier("More than 39 million"), ("More than", "39 million"))
        self.assertEqual(split_qualifier("39M+"), ("", "39M+"))
        fnt, _ = fit_stat("39 million")
        self.assertLessEqual(fnt.getlength("39 million"), TEXT_W)


class NewsDesignTest(unittest.TestCase):
    def test_every_news_theme_keeps_text_readable_on_its_surfaces(self):
        from shorts.design import THEMES
        for name, t in THEMES.items():
            for fg, bg in ((t["BG"], t["ACCENT"]), (t["BG"], t["HIGHLIGHT"]), (t["PAPER_INK"], t["PAPER"]),
                           (WHITE, t["BG"]), (t["ACCENT"], t["BG"])):
                self.assertGreaterEqual(contrast(fg, bg), 4.5, (name, fg, bg))

    def test_a_story_theme_reaches_every_graphic_before_it_loads(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "story.json")
            with open(path, "w") as f:
                json.dump({"theme": "news_night", "beats": []}, f)
            code = ("import sys; from shorts import theme; theme.from_argv(sys.argv[1:]); "
                    "from shorts.graphics import cards, news; from shorts import design; "
                    "print(cards.BG, news.ACCENT, design.HEADER_Y > design.NEWS_BOTTOM)")
            env = {k: v for k, v in os.environ.items() if k != "SHORTS_THEME"}
            out = subprocess.run([sys.executable, "-c", code, d], capture_output=True, text=True, env=env,
                                 cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.assertEqual(out.stdout.strip(), "(7, 12, 28) (77, 163, 255) True", out.stderr)

    def test_the_news_chrome_stays_inside_the_safe_area_and_clear_of_card_headers(self):
        from shorts.graphics import news
        from shorts.design import NEWS_BOTTOM, SAFE_TOP
        beats = [{"kind": "hook", "text": "Fed holds rates as prices cool", "story": 0},
                 {"kind": "stat", "value": "4.5%", "label": "The Fed's benchmark rate", "story": 1},
                 {"kind": "text", "text": "x", "story": 1},
                 {"kind": "text", "text": "x", "story": 2},
                 {"kind": "end", "text": "What to watch today", "story": 0}]
        story = {"beats": beats, "theme": "news_morning", "edition": {"label": "Morning Brief", "dateline": "TUE, DEC 1", "stories": [
            "Fed holds rates steady", "A very long strap about an egg recall that keeps going across states "
                                      "and needs cutting to fit"]}}
        chrome = news.chrome(story, [FRAMES] * len(beats), FPS)
        self.assertEqual([(c.story_in, c.story_out) for c in chrome],
                         [(False, False), (True, False), (False, True), (True, True), (False, False)])
        self.assertLessEqual(chrome[3].strap.width, TEXT_W)
        graphics, timeline = [], []
        for i, (b, c) in enumerate(zip(beats, chrome)):
            b.update(index=i, captions=True)
            toks = tokens("one two three four five six seven eight")
            g = BeatGraphics(b, FRAMES, toks, 0.0, True)
            g._lower_thirds = [c]
            graphics.append((g, Captions(toks, 0, FRAMES)))
            timeline.append({"frames": FRAMES})
        self.assertEqual(audit(graphics, timeline, beats), [])
        self.assertGreaterEqual(news.NEWS_RAIL_Y, SAFE_TOP)
        self.assertEqual(news.chrome({**story, "theme": None}, [FRAMES] * len(beats), FPS), [])
        self.assertLess(NEWS_BOTTOM, 450)       # the first card element (stat kicker) starts below the chrome


if __name__ == "__main__":
    unittest.main()
