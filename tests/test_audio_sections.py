import unittest

from shorts.layers.audio import AudioLayer
from shorts.layers.narrative import NarrativeLayer
from shorts.sound import _get_layer_sfx_cues, _get_layer_silence_moments, _music_volume_expression


class SectionAudioTest(unittest.TestCase):
    def setUp(self):
        self.beats = [
            {"kind": "hook", "section": "hook", "duration": 4, "vo": "A hook"},
            {"kind": "stat", "section": "evidence", "duration": 10, "vo": "A number", "value": "40%"},
            {"kind": "text", "section": "rehook", "duration": 3, "vo": "One more thing"},
            {"kind": "text", "section": "turn", "duration": 4, "vo": "But this changes"},
            {"kind": "text", "section": "payoff", "duration": 5, "vo": "Here is why"},
            {"kind": "end", "section": "ending", "duration": 2, "vo": "What do you think"},
        ]
        self.narrative = NarrativeLayer().build_from_beats(self.beats)
        self.audio = AudioLayer().build_from_beats(self.beats, self.narrative)

    def test_sfx_are_limited_to_section_changes_and_graphic_reveals(self):
        cues = self.audio["sfx_strategy"]["cues"]
        self.assertEqual([(cue["beat_index"], cue["type"]) for cue in cues],
                         [(1, "hit"), (2, "whoosh"), (3, "hit")])
        self.assertEqual(cues[2]["purpose"], "turn_section_change")

    def test_section_cues_and_silences_use_actual_timeline_boundaries(self):
        timeline = [{"start": n, "frames": 30} for n in (0, 120, 420, 510, 630, 780)]
        cues = _get_layer_sfx_cues(self.audio, timeline)
        self.assertEqual(cues[0]["at_second"], 4.4)
        self.assertEqual(cues[1]["at_second"], 14)
        self.assertEqual(cues[2]["at_second"], 17)
        silences = _get_layer_silence_moments(self.audio, timeline)
        self.assertEqual([(s["at_second"], s["reason"]) for s in silences],
                         [(16.65, "before_turn"), (20.75, "before_payoff")])

    def test_planned_silences_duck_music_without_cutting_voiceover(self):
        expression = _music_volume_expression({"drop": (5, 5.9)},
                                              [{"at_second": 10, "duration": 0.25}], 20)
        self.assertIn("0.06", expression)
        self.assertIn("0.05", expression)
        self.assertIn("10.000", expression)


if __name__ == "__main__":
    unittest.main()
