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


if __name__ == "__main__":
    unittest.main()
