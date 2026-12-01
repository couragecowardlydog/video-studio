import unittest
from unittest.mock import patch

from shorts.graphics import generated
from shorts.graphics.generated import web


class HypotheticalConstituencyBoundaryTest(unittest.TestCase):
    def test_registered_example_validates_without_web_lane(self):
        generated.reload()
        name = "hypothetical_constituency_boundary"
        self.assertIn(name, generated.TEMPLATES)
        template = generated.TEMPLATES[name]
        with patch.object(web.web_render, "available", return_value=False):
            self.assertEqual(template.problems(template.example), [])
