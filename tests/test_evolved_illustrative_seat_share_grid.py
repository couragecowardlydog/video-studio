import unittest
from unittest.mock import call, patch

from shorts.graphics import generated
from shorts.graphics.generated import web


NAME = "illustrative_seat_share_grid"


class IllustrativeSeatShareGridTest(unittest.TestCase):
    def setUp(self):
        generated.reload()

    def test_registered_example_validates_without_web_lane(self):
        self.assertIn(NAME, generated.TEMPLATES)
        template = generated.TEMPLATES[NAME]
        with patch.object(web.web_render, "available", return_value=False):
            self.assertEqual(template.problems(template.example), [])

    def test_narration_markers_override_example_times(self):
        template = generated.TEMPLATES[NAME]
        with patch.object(template, "setup"):
            beat = template(template.example, 4 * web.FPS)
        self.assertEqual(beat._prepare()["settled"], 2.5)

        with patch.object(beat, "cue", side_effect=[0.7, 1.8, 2.9]) as cue:
            ready = beat._prepare()
        self.assertEqual(cue.call_args_list, [
            call(beat.items[0], 0.5),
            call(beat.items[1], 1.5),
            call({"cue": "twenty percent"}, 2.5),
        ])
        bloc, total = ready["data"]["items"]
        self.assertEqual((bloc["value"], total["value"]), (20, 100))
        self.assertEqual((bloc["at"], total["at"], total["share_at"]), (0.7, 1.8, 2.9))
        self.assertEqual(ready["settled"], 2.9)
