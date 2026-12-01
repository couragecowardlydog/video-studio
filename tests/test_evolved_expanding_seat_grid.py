import unittest
from unittest.mock import patch

from shorts.graphics import generated
from shorts.graphics.generated import web


class ExpandingSeatGridTest(unittest.TestCase):
    def test_registered_example_validates_without_web_lane(self):
        generated.reload()
        self.assertIn("expanding_seat_grid", generated.TEMPLATES)
        template = generated.TEMPLATES["expanding_seat_grid"]
        with patch.object(web.web_render, "available", return_value=False):
            self.assertEqual(template.problems(template.example), [])
