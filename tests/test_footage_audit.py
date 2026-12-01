import unittest

from PIL import Image, ImageDraw, ImageFont

from shorts.footage_audit import frame_has_text_like_edges


class FootageAuditTest(unittest.TestCase):
    def test_text_like_edge_check_flags_subtitles_without_ocr(self):
        blank = Image.new("RGB", (1080, 1920), (25, 25, 25))
        with_text = blank.copy()
        ImageDraw.Draw(with_text).text((150, 1650), "SUBTITLES BURNED INTO THIS FOOTAGE",
                                       font=ImageFont.load_default(size=48), fill="white")
        self.assertFalse(frame_has_text_like_edges(blank))
        self.assertTrue(frame_has_text_like_edges(with_text))


if __name__ == "__main__":
    unittest.main()
