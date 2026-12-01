import unittest
from unittest.mock import patch

from PIL import Image

from shorts.core import FPS
from shorts.graphics.generated import build, catalog, problems
from shorts.graphics.text import text_img


class ScheduledVoteCardTests(unittest.TestCase):
    def setUp(self):
        self.spec = {
            'template': 'scheduled_vote_card',
            'note': 'The Times of India',
            'items': [{'label': 'Lok Sabha vote', 'when': 'December 1, 2026', 'display': '4 p.m.'}],
        }

    def test_registry_builds_a_full_card_that_holds_for_four_seconds(self):
        self.assertIn('scheduled_vote_card', {entry['template'] for entry in catalog()})
        self.assertEqual(problems(self.spec), [])
        frames = 4 * FPS
        with patch('shorts.graphics.generated.scheduled_vote_card.text_img', wraps=text_img) as render_text:
            card = build({'graphic': self.spec}, frames)
            self.assertEqual([call.args[0] for call in render_text.call_args_list], [
                'Scheduled', 'Lok Sabha vote', 'DECEMBER 1, 2026', '4 p.m.', 'Source: The Times of India',
            ])

        def render(frame):
            canvas = Image.new('RGBA', (1080, 1920))
            card.draw(canvas, frame)
            return canvas

        first = render(0)
        alpha = first.getchannel('A')
        left, top, right, bottom = alpha.getbbox()
        self.assertGreaterEqual(left, 72)
        self.assertGreaterEqual(top, 300)
        self.assertLessEqual(right, 1008)
        self.assertLessEqual(bottom, 1160)
        for y0, y1 in ((300, 420), (420, 600), (600, 740), (740, 900), (900, 1160)):
            self.assertIsNotNone(alpha.crop((0, y0, 1080, y1)).getbbox())
        expected = first.tobytes()
        for frame in (frames // 2, frames - 1):
            self.assertEqual(card.frame_state(frame), card.frame_state(0))
            self.assertTrue(render(frame).tobytes() == expected)
        self.assertEqual(card.events, [])

    def test_requires_one_event_with_title_date_time_and_source(self):
        for field in ('label', 'when', 'display'):
            with self.subTest(field=field):
                item = {**self.spec['items'][0], field: None}
                self.assertTrue(problems({**self.spec, 'items': [item]}))
        self.assertTrue(problems({**self.spec, 'note': ' '}))
        self.assertTrue(problems({**self.spec, 'items': self.spec['items'] * 2}))
