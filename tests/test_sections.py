import json
import os
import tempfile
import unittest
from PIL import ImageDraw
from PIL import Image

from shorts.compose import black_alpha, build_graphics
from shorts.design import SECTION_STYLES, section_for
from shorts.graphics.audit import audit, frame_difference
from shorts.graphics.cards import BeatGraphics
from shorts.layers.narrative import NarrativeLayer
from shorts.layers.pacing import PacingLayer
from shorts.layers.visual import VisualLayer
from shorts.story import load


class _Box:
    dim = None

    def draw(self, canvas, frame):
        ImageDraw.Draw(canvas).rectangle((100, 1100, 360, 1160), fill=(255, 255, 255, 255))


class _Overlay:
    def state(self, _time):
        return True

    def draw(self, canvas, _state):
        ImageDraw.Draw(canvas).rectangle((120, 1110, 380, 1170), fill=(255, 255, 255, 255))


class ReelSectionsTest(unittest.TestCase):
    def test_treatment_purposes_map_to_canonical_sections(self):
        expected = {
            "hook": "hook",
            "setup": "context",
            "stakes": "context",
            "evidence": "evidence",
            "escalation": "evidence",
            "rehook": "rehook",
            "turn": "turn",
            "payoff": "payoff",
            "takeaway": "payoff",
            "question": "ending",
        }
        for purpose, section in expected.items():
            with self.subTest(purpose=purpose):
                self.assertEqual(section_for(purpose), section)

    def test_legacy_story_sections_are_inferred_and_explicit_invalid_values_fail(self):
        story = {"beats": [
            {"kind": "hook", "text": "The opening", "queries": ["opening"]},
            {"kind": "text", "turn": True, "vo": "The twist", "queries": ["turn"]},
            {"kind": "end", "text": "A question", "queries": ["ending"]},
        ]}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(story, f)
            path = f.name
        try:
            loaded = load(path)
            self.assertEqual([beat["section"] for beat in loaded["beats"]], ["hook", "turn", "ending"])
            loaded["beats"][1]["section"] = "middle"
            with open(path, "w") as f:
                json.dump(loaded, f)
            with self.assertRaisesRegex(SystemExit, "unknown section"):
                load(path)
        finally:
            os.unlink(path)

    def test_narrative_and_pacing_layers_use_section_and_actual_beat_durations(self):
        sections = ["hook", "context", "evidence", "turn", "payoff", "ending"]
        durations = [4, 10, 30, 15, 20, 10]
        beats = [
            {"kind": kind, "section": section, "duration": duration, "vo": "A fact"}
            for kind, section, duration in zip(
                ["hook", "title", "text", "text", "text", "end"], sections, durations
            )
        ]
        narrative = NarrativeLayer().build_from_beats(beats)
        pacing = PacingLayer().build_from_beats(beats, narrative, {"compositions": []})
        visual = VisualLayer().build_from_beats(beats, narrative)
        self.assertEqual(list(narrative["beat_to_act"].values()), sections)
        self.assertEqual(narrative["total_duration_target_s"], 89)
        self.assertEqual(pacing["total_video_duration_s"], 89)
        self.assertEqual([row["duration"] for row in visual["rhythm"]["events"]], durations)
        self.assertEqual([row["duration"] for row in pacing["shot_durations"]], durations)
        self.assertTrue(all(section in SECTION_STYLES for section in sections))
        self.assertEqual({row["reasoning"] for row in pacing["shot_durations"]}, {"hook_pacing", "context_pacing",
                         "evidence_pacing", "turn_pacing", "payoff_pacing", "ending_pacing"})

    def test_audit_reports_caption_graphic_collisions(self):
        beat = {"kind": "text", "section": "evidence"}
        graphics = [(_Box(), _Overlay())]
        timeline = [{"frames": 6 * 30}]
        problems = audit(graphics, timeline, [beat])
        self.assertTrue(any("caption overlaps" in message for _, message in problems))

    def test_turn_uses_a_section_card_and_passes_the_visual_audit(self):
        beat = {"kind": "text", "section": "turn", "vo": "But the refund was for the digital copy.",
                "source": "PlayStation Support"}
        graphic = BeatGraphics(beat, 6 * 30, [], 0.0, False)
        self.assertEqual(graphic.component, "turn")
        self.assertEqual(audit([(graphic, None)], [{"frames": 6 * 30}], [beat]), [])

    def test_section_transition_only_dips_at_rehook_or_turn_boundaries(self):
        timeline = [{"start": 0, "kind": "hook"}, {"start": 30, "kind": "text"},
                    {"start": 60, "kind": "text"}, {"start": 90, "kind": "text"}]
        beats = [{"section": "hook"}, {"section": "evidence"}, {"section": "evidence"},
                 {"section": "turn"}]
        self.assertEqual(black_alpha(30, timeline, 120, True, beats), 0)
        self.assertEqual(black_alpha(60, timeline, 120, True, beats), 0)
        self.assertEqual(black_alpha(90, timeline, 120, True, beats), 1)

    def test_end_card_uses_the_host_channel_as_brand(self):
        beats = [{"kind": "hook", "section": "hook", "text": "A story starts here", "captions": False},
                 {"kind": "end", "section": "ending", "text": "Would you choose this route?",
                  "cta": "Tell us", "captions": False}]
        timeline = [{"index": 0, "kind": "hook", "start": 0, "frames": 6 * 30, "tokens": []},
                    {"index": 1, "kind": "end", "start": 6 * 30, "frames": 6 * 30, "tokens": []}]
        graphics, _, _ = build_graphics({"beats": beats, "host": {"name": "Maya", "role": "Host",
                                                                  "channel": "Signal"}}, timeline, {})
        self.assertEqual(graphics[1][0].beat["brand"], "Signal")

    def test_loop_boundary_metric_is_zero_for_identical_frames(self):
        first = Image.new("RGB", (4, 4), (10, 20, 30))
        same = Image.new("RGB", (4, 4), (10, 20, 30))
        different = Image.new("RGB", (4, 4), (13, 23, 33))
        self.assertEqual(frame_difference(first, same), 0)
        self.assertEqual(frame_difference(first, different), 3)


if __name__ == "__main__":
    unittest.main()
