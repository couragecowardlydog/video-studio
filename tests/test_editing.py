import tempfile
import unittest
import wave
from unittest.mock import patch

import numpy as np

from shorts import compose, narration, sound, timeline
from shorts.graphics.cards import BeatGraphics
from shorts.graphics.captions import Captions


class AlignmentTests(unittest.TestCase):
    def align(self, lines, words, pauses=(), duration=5.0):
        data = {"words": [{"w": w, "s": s, "e": e} for w, s, e in words],
                "pause_starts": [s for s, _ in pauses],
                "pause_ends": [e for _, e in pauses], "duration": duration}
        with patch.object(narration, "_transcript", return_value=data):
            return narration.align("take.wav", lines, ".")

    def test_onset_does_not_skip_first_word_for_later_pause(self):
        result = self.align(
            ["Record high.", "But memory got expensive."],
            [("Record", 0.1, 0.4), ("high", 0.4, 0.8), ("But", 1.4, 1.52),
             ("memory", 1.52, 2.0), ("got", 2.0, 2.2), ("expensive", 2.2, 2.6)],
            [(0.9, 1.403), (1.555, 1.864)])
        self.assertAlmostEqual(result["onsets"][1], 1.403)
        self.assertTrue(all(t["e"] > t["s"] for row in result["lines"] for t in row))

    def test_numbers_and_percentages_map_to_spoken_span(self):
        result = self.align(
            ["Up sixteen hundred percent in a year."],
            [("Up", 0.1, 0.3), ("1600%", 0.3, 1.3), ("in", 1.3, 1.5),
             ("a", 1.5, 1.6), ("year", 1.6, 2.0)])
        number = result["lines"][0][1:4]
        self.assertAlmostEqual(number[0]["s"], 0.3)
        self.assertAlmostEqual(number[-1]["e"], 1.3)
        self.assertTrue(all(t["e"] > t["s"] for t in number))
        self.assertEqual(result["matched_words"], result["total_words"])

    def test_missing_spoken_ending_is_not_fabricated(self):
        with self.assertRaisesRegex(SystemExit, "unmatched"):
            self.align(["Bubble or backbone? Tell me below."],
                       [("Bubble", 0.1, 0.4), ("or", 0.4, 0.5), ("backbone", 0.5, 1.0)])

    def test_split_decimal_and_currency_notation(self):
        result = self.align(["Four point eight billion dollars from data centers."],
                            [("$4", 0.1, 0.4), (".8", 0.4, 0.7), ("billion", 0.7, 1.0),
                             ("from", 1.0, 1.2), ("data", 1.2, 1.4), ("centers", 1.4, 1.7)])
        self.assertEqual(result["matched_words"], result["total_words"])
        self.assertAlmostEqual(result["lines"][0][4]["e"], 1.0)

    def test_point_is_not_always_a_decimal(self):
        result = self.align(["The point of no return."],
                            [("The", 0.1, 0.3), ("point", 0.3, 0.5), ("of", 0.5, 0.7),
                             ("no", 0.7, 0.9), ("return", 0.9, 1.2)])
        self.assertEqual(result["matched_words"], result["total_words"])

    def test_zero_length_word_can_use_preceding_measured_speech_onset(self):
        result = self.align(
            ["But memory got expensive. Consumer sales fell."],
            [("But", 0.1, 0.3), ("memory", 0.3, 0.6), ("got", 0.6, 0.8),
             ("expensive", 0.8, 1.2), ("Consumer", 2.0, 2.0),
             ("sales", 2.0, 2.3), ("fell", 2.3, 2.5)],
            [(1.3, 1.7)])
        self.assertAlmostEqual(result["lines"][0][4]["s"], 1.7)
        self.assertGreater(result["lines"][0][4]["e"], result["lines"][0][4]["s"])

    def test_unrelated_audio_is_rejected(self):
        with self.assertRaisesRegex(SystemExit, "match"):
            self.align(["The stock fell sharply today."],
                       [("The", 0.1, 0.2), ("weather", 0.2, 0.6), ("is", 0.6, 0.8),
                        ("sunny", 0.8, 1.0)])

    def test_pause_edit_remaps_word_times_with_audio(self):
        vo = {"onsets": [0.1, 2.0], "speech_end": 2.4, "duration": 2.5,
              "pauses": [(0.5, 2.0)],
              "lines": [[{"text": "First", "s": 0.1, "e": 0.5}],
                        [{"text": "Next", "s": 2.0, "e": 2.4}]]}
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(narration, "decode", return_value=np.ones(120000, np.float32) * 0.1):
                path, result = narration.edit_pauses("test.wav", vo, 0.5, {}, folder)
            self.assertAlmostEqual(result["lines"][1][0]["s"], 1.0)
            with wave.open(path) as audio:
                self.assertAlmostEqual(audio.getnframes() / audio.getframerate(), result["duration"])

    def test_pickup_replaces_only_failed_line_audio(self):
        error = narration.IncompleteNarration("missing ending", 1, 1.0, 2.0)
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(narration, "synthesize", return_value="pickup.wav"), \
                    patch.object(narration, "decode", side_effect=[
                        np.ones(3 * 48000, np.float32) * 0.1,
                        np.ones(48000 // 2, np.float32) * 0.2]):
                path = narration.repair_line("original.wav", ["First", "Second"], {}, folder, error)
            with wave.open(path) as audio:
                pcm = np.frombuffer(audio.readframes(audio.getnframes()), "<i2") / 32767
            self.assertAlmostEqual(len(pcm) / 48000, 2.5)
            self.assertAlmostEqual(pcm[24000], 0.1, places=4)
            self.assertAlmostEqual(pcm[60000], 0.2, places=4)
            self.assertAlmostEqual(pcm[96000], 0.1, places=4)


class VisualCueTests(unittest.TestCase):
    def test_short_caption_does_not_mask_next_spoken_chunk(self):
        captions = Captions([{"text": "Yes.", "s": 0.2, "e": 0.24},
                             {"text": "No.", "s": 0.32, "e": 0.5}], 0, 30)
        self.assertLessEqual(captions.chunks[0]["e"], captions.chunks[1]["s"])
        self.assertEqual(captions.state(0.35)[0], 1)

    def test_explicit_shot_cue_must_exist(self):
        beat = {"index": 0, "kind": "text", "emphasis": [],
                "shots": [{"query": "server"}, {"query": "phone", "at": "typo"}]}
        vo = {"onsets": [0.1], "speech_end": 3.0,
              "lines": [[{"text": "Hello", "s": 0.1, "e": 0.5}]]}
        with self.assertRaisesRegex(SystemExit, "shot cue"):
            timeline.build([beat], vo)

    def test_tight_cue_fails_hand_written_story_but_is_dropped_for_agent_story(self):
        beat = {"index": 0, "kind": "text", "emphasis": [],
                "shots": [{"query": "server"}, {"query": "phone", "at": "Hello"}, {"query": "city"}]}
        vo = {"onsets": [0.1], "speech_end": 3.0,
              "lines": [[{"text": "Hello", "s": 0.1, "e": 0.5}, {"text": "world", "s": 0.6, "e": 1.0}]]}
        with self.assertRaisesRegex(SystemExit, "less than"):
            timeline.build([dict(beat)], vo)
        shots = timeline.build([dict(beat)], vo, {"flexible_cues": True})[0][0]["shots"]
        self.assertEqual(len(shots), 3)
        self.assertTrue(all(s["frames"] >= timeline.MIN_SHOT for s in shots))

    def test_stat_finishes_and_hits_on_spoken_number(self):
        tokens = [{"text": "Up", "s": 4.1, "e": 4.3},
                  {"text": "sixteen", "s": 4.3, "e": 4.6},
                  {"text": "hundred", "s": 4.6, "e": 4.9},
                  {"text": "percent", "s": 4.9, "e": 5.2}]
        graphic = BeatGraphics({"kind": "stat", "value": "+1,682%",
                                "value_cue": "sixteen hundred percent"}, 90, tokens, 4.0, True)
        self.assertAlmostEqual(graphic.counter["t0"] + graphic.counter["dur"], 1.2)
        self.assertAlmostEqual(graphic.events[0][0], 1.2)

    def test_cta_does_not_appear_before_the_spoken_invitation(self):
        graphic = BeatGraphics(
            {"kind": "end", "text": "Bubble or backbone?", "cta": "Comment below",
             "cta_cue": "Tell me below"},
            180, [{"text": "Tell", "s": 4.0, "e": 4.2},
                  {"text": "me", "s": 4.2, "e": 4.3},
                  {"text": "below", "s": 4.3, "e": 4.6}], 0.0, False)
        self.assertEqual(graphic.els[-1].alpha(3.9), 0)
        self.assertGreater(graphic.els[-1].alpha(4.2), 0)


class MusicTests(unittest.TestCase):
    def test_short_non_looping_music_is_not_silently_repeated(self):
        with patch.object(sound, "lufs", return_value=-18), \
                patch.object(sound, "probe_duration", return_value=20):
            with self.assertRaisesRegex(SystemExit, "does not cover"):
                sound.mix("video.mp4", "voice.wav", 30 * 43, "out.mp4",
                          music={"path": "short.mp3", "start": 2})

    def test_silent_sound_cannot_get_a_success_shaped_level(self):
        with patch.object(sound, "lufs", return_value=-70):
            with self.assertRaisesRegex(SystemExit, "silent"):
                sound._lufs("silent.wav")

    def test_descriptive_library_query_broadens_instead_of_crashing(self):
        hits = {"upbeat pop": [{"path": "pop.mp3"}]}
        with patch.object(sound.freesound, "fetch", side_effect=lambda q, *a, **k: hits.get(q, [])) as fetch, \
                patch.object(sound, "env", return_value="key"):
            item = sound._get({"query": "upbeat pop groove, energetic piano; 110 BPM", "gain_db": -16})
            self.assertEqual(item, {"path": "pop.mp3", "gain_db": -16})
            self.assertEqual(fetch.call_args_list[-1].args[0], "upbeat pop")
            with self.assertRaisesRegex(SystemExit, "no CC0 sound"):
                sound._get({"query": "nothing matches"})


if __name__ == "__main__":
    unittest.main()


class FootageSelectionTests(unittest.TestCase):
    def _select(self, clips, verdict, query="bus window"):
        """clips: {name: mean luma}. verdict: judge scores {name: fit}, or None when the judge is unavailable."""
        from shorts import footage
        cands = [{"id": n, "query": query, "url": f"https://pexels.com/video/{name}-{n}", "rank": n, "portrait": True,
                  "author": "a", "width": 1080, "height": 1920, "duration": 6, "link": name}
                 for n, name in enumerate(clips)]
        download = lambda c, *a, **k: {"id": c["id"], "query": query, "url": c["url"], "author": "a",
                                       "path": c["link"] + ".mp4"}
        analysis = lambda path, _: {"duration": 6.0, "samples": [{"t": t / 6, "motion": 0.02,
                                                                  "luma": clips[path[:-4]]} for t in range(36)]}
        scores = None if verdict is None else {n: {"fit": verdict[name], "why": name}
                                                for n, name in enumerate(clips)}
        timeline = [{"index": 0, "kind": "hook", "shots": [{"queries": [query], "frames": 60}]}]
        with patch.object(footage.pexels, "search", return_value=cands), \
                patch.object(footage.pexels, "download", side_effect=download) as dl, \
                patch.object(footage.footage_judge, "rate", return_value=[scores]), \
                patch.object(footage, "analyze", side_effect=analysis):
            footage.select({}, timeline, "key", "/tmp")
        return timeline[0]["shots"][0], [c.args[0]["link"] for c in dl.call_args_list]

    def test_near_black_clip_loses_to_a_less_relevant_lit_one(self):
        shot, _ = self._select({"bus-window-dark": 31.5, "lit": 90.0}, None)
        self.assertEqual(shot["clip"], "lit.mp4")
        self.assertEqual(shot["judged"], "title")

    def test_judged_fit_beats_title_words_and_only_the_best_are_downloaded(self):
        # "lemon-slices-bus-window" matches the query's words but the judge saw lemons, not a bus.
        clips = {"lemon-slices-bus-window": 90.0, "coach-interior": 90.0, "meh-1": 90.0, "meh-2": 90.0}
        shot, downloaded = self._select(clips, {"lemon-slices-bus-window": 1, "coach-interior": 9, "meh-1": 5,
                                                "meh-2": 4})
        self.assertEqual(shot["clip"], "coach-interior.mp4")
        self.assertEqual((shot["fit"], shot["judged"]), (9, "vision"))
        self.assertNotIn("lemon-slices-bus-window", downloaded)


class HostCardTests(unittest.TestCase):
    def test_host_card_is_attached_even_when_the_beat_has_no_captions(self):
        story = {"beats": [{"kind": "text", "captions": False, "kicker": ""}],
                 "layers": {"text": {"lower_thirds": []}},
                 "host": {"name": "Maya Chen", "channel": "Signal & Story", "role": "News & explainers"}}
        timeline = [{"start": 0, "frames": 60, "tokens": []}]
        graphics, _, _ = compose.build_graphics(story, timeline, None)
        self.assertEqual(len(graphics[0][0]._lower_thirds), 1)
        self.assertEqual(graphics[0][0]._lower_thirds[0].text, "Maya Chen | Signal & Story")
        self.assertEqual(graphics[0][0]._lower_thirds[0].subtext, "News & explainers")
