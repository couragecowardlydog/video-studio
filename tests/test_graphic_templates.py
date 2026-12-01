import unittest

from shorts.core import FPS
from shorts.graphics import generated
from shorts.graphics.audit import audit


class ExplanationTemplatesTest(unittest.TestCase):
    def test_templates_register_and_validate_hand_authored_specs(self):
        for name in ("steps", "two_paths", "quote", "recap"):
            with self.subTest(template=name):
                template = generated.TEMPLATES[name]
                spec = template.example
                self.assertEqual(template.problems(spec), [])

    def test_quote_requires_source_and_two_paths_requires_two_items(self):
        quote = dict(generated.TEMPLATES["quote"].example)
        quote.pop("note")
        self.assertIn("quote needs a source in note", generated.problems(quote))

        paths = dict(generated.TEMPLATES["two_paths"].example)
        paths["items"] = paths["items"][:1]
        self.assertTrue(any("needs 2-2 items" in issue for issue in generated.problems(paths)))

    def test_explanation_templates_render_inside_safe_area(self):
        beats, graphics, timeline = [], [], []
        for i, name in enumerate(("steps", "two_paths", "quote", "recap")):
            spec = generated.TEMPLATES[name].example
            beat = {"kind": "graphic", "section": "evidence" if name != "recap" else "payoff",
                    "graphic": spec, "captions": False}
            beats.append(beat)
            graphics.append((generated.build(beat, 8 * FPS), None))
            timeline.append({"frames": 8 * FPS})
        self.assertEqual(audit(graphics, timeline, beats), [])


if __name__ == "__main__":
    unittest.main()
