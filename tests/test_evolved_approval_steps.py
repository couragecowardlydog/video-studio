import unittest
from unittest.mock import patch

from shorts.graphics import generated
from shorts.graphics.generated import web


class ApprovalStepsTest(unittest.TestCase):
    def test_registered_example_validates_without_web_lane(self):
        generated.reload()
        self.assertIn("approval_steps", generated.TEMPLATES)
        template = generated.TEMPLATES["approval_steps"]
        with patch.object(web.web_render, "available", return_value=False):
            self.assertEqual(template.problems(template.example), [])
