"""Studio crew tests. Every vendor is replaced through the same ports/registries production uses,
which is itself the proof that vendors are swappable."""
import copy
import json
import os
import shutil
import subprocess
import tempfile
import unittest

from shorts import ai, telemetry
from shorts.studio import crew, economics, engineer, evolve, hosts, length, memory, playbook, plugins, qa
from shorts.studio.ports import MediaProbe, MediaReport, Renderer, RenderResult, Trend, TrendSource
from shorts.studio.team import director

HEADLINES = [{"title": "Carmaker to ship sodium-ion battery cars next year", "source": "Reuters", "date": "Nov 20, 2026"},
             {"title": "Sodium packs could cost 40% less than lithium", "source": "Bloomberg", "date": "Nov 21, 2026"}]

SCRIPT = {"title": "Salt batteries are coming", "description": "Sources: Reuters, Bloomberg #batteries #ev",
          "beats": [
              {"kind": "hook", "vo": "Your phone battery is about to get a strange new rival, and it is made of ordinary salt.",
               "text": "A battery made of salt?", "queries": ["salt crystals macro"]},
              {"kind": "title", "vo": "Sodium batteries are coming.", "text": "Sodium batteries are coming"},
              {"kind": "text", "vo": "Reuters reports a major carmaker will ship cars with sodium ion packs next year, "
                                     "cutting costs for buyers in Europe and Asia.", "queries": ["electric car factory"]},
              {"kind": "stat", "vo": "Analysts at Bloomberg say these packs could cost about forty percent less than lithium cells.",
               "value": "40%", "value_cue": "forty percent less", "label": "cheaper than lithium", "source": "Bloomberg"},
              {"kind": "text", "turn": True, "vo": "But here is the twist. Sodium is heavier, so for now the first wave "
                                                   "will power city cars and home storage, not long road trips."},
              {"kind": "end", "vo": "Would you buy a cheaper car with a shorter range? Tell me below.",
               "cta": "What do you think? Comment below.", "cta_cue": "Tell me below"}]}

GOOD_SCORES = {k: 8 for k in playbook.RUBRIC}


def answers():
    return {
        "brief": {"topic": "sodium batteries", "archetype": "explainer", "angle": "salt could undercut lithium",
                  "audience_value": "understand the next battery", "emotion": "curiosity", "why_now": "first cars ship",
                  "headline_ids": [0, 1], "suitability": 8, "target_duration_s": 40, "risks": [], "ticker": "",
                  "skip": False},
        "script": copy.deepcopy(SCRIPT),
        "review": {"scores": dict(GOOD_SCORES), "issues": [], "rulings": [], "unsupported_claims": [],
                   "strongest_moment": "turn", "ship_condition": "", "summary": "solid"},
        "cold_viewer": {"understood": True, "retell": "A sodium battery could make electric cars cheaper.",
                        "opening_promise": "Why salt could matter for cars", "ending_payoff": "Explains the price impact",
                        "confusion": ""},
        "revision": {"responses": [{"id": "n1", "decision": "accept", "reason": ""}], "angle": "salt vs lithium",
                     "script": copy.deepcopy(SCRIPT)},
        "ruling": {"decision": "ship", "reason": "clear value; open notes are polish", "expected_impact": "knows why"},
        "edit_plan": {"beats": [{"index": 2, "kind": "text", "montage": False, "captions": True, "emphasis": [],
                                 "pause_before": 0, "ambience": "",
                                 "shots": [{"query": "car assembly line", "at": ""},
                                           {"query": "battery cells", "at": "sodium ion packs"},
                                           {"query": "never said", "at": "words that are not spoken"}]}],
                      "thumbnail_prompt": "a glowing battery made of salt crystals", "style_note": "clean"},
        "sound_plan": {"voice_persona": "warm",
                       "direction": {"character": "a curious friend", "affect": "", "tone": "warm", "pacing": "160 wpm",
                                     "emotional_arc": "", "emphasis": "", "breath_and_pauses": ""},
                       "delivery": [{"beat": 0, "emotion": "playful disbelief", "pace": "conversational",
                                     "stress": ["salt", "never said"], "note": "smile on the last word"},
                                    {"beat": 4, "emotion": "honest caution", "pace": "slow", "stress": ["heavier"],
                                     "note": ""},
                                    {"beat": 99, "emotion": "out of range", "pace": "brisk", "stress": [], "note": ""}],
                       "music_query": "Curious pulse, light synths, 110 BPM; royalty-free",
                       "music_gain_db": -40, "drop_at_turn": True, "max_pause": 2.0,
                       "sfx": {"whoosh": "soft whoosh", "hit": "", "riser": "tension riser", "drop": "sub drop"},
                       "by_kind": {"title": "whoosh", "text": "none", "stat": "hit", "headline": "none", "end": "drop"}},
        "mutation": {"hypothesis": "a question hook lifts hook scores",
                     "changes": [{"path": "story.hook_patterns", "op": "append",
                                  "value_json": json.dumps("Open with a question the viewer cannot answer"),
                                  "rationale": "hook is the weakest criterion"},
                                 {"path": "gates.min_words", "op": "set", "value_json": "1", "rationale": "not allowed"}]},
    }


class FakeAI(ai.Provider):
    name = "fake"
    answers, calls = {}, []

    def generate(self, model, prompt, **kw):
        FakeAI.calls.append(kw.get("schema_name"))
        answer = FakeAI.answers[kw["schema_name"]]
        if isinstance(answer, list):            # a scripted sequence of turns; the last one repeats
            answer = answer.pop(0) if len(answer) > 1 else answer[0]
        data = copy.deepcopy(answer)
        return ai.TextResult(text=json.dumps(data), data=data, usage=ai.Usage(input_tokens=1000, output_tokens=100))

    def image(self, model, prompt, **kw):
        FakeAI.calls.append("image")
        return ai.ImageResult(image=b"\x89PNG fake", format="png", usage=ai.Usage(output_tokens=1000))

    def moderate(self, model, text):
        return ai.ModerationResult(flagged=False, categories=[])

    def search(self, model, query, **kwargs):
        return ai.SearchResult(answer="Sodium batteries use sodium instead of lithium; researchers report lower-cost materials.",
                               sources=[ai.Source("https://example.test/battery", "Battery research")],
                               queries=["sodium battery cost"], usage=ai.Usage(input_tokens=100, search_calls=1))


class FakeTrends(TrendSource):
    name = "fake"

    def fetch(self, region, limit):
        return [Trend("sodium batteries", "50K+", HEADLINES, region)]

    def coverage(self, topic, region):
        return HEADLINES


class FakeRenderer(Renderer):
    """Behaves like the real subprocess: writes video + alignment and meters TTS straight to the ledger."""
    name = "fake"
    calls = 0
    timeline = None

    def render(self, story_path, run_dir):
        FakeRenderer.calls += 1
        build = os.path.join(run_dir, "build")
        os.makedirs(build, exist_ok=True)
        if FakeRenderer.timeline:
            with open(os.path.join(build, "timeline.json"), "w") as f:
                json.dump(FakeRenderer.timeline, f)
        with open(os.path.join(build, "alignment.json"), "w") as f:
            json.dump({"matched_words": 98, "total_words": 100}, f)
        video = os.path.join(run_dir, "video.mp4")
        with open(video, "wb") as f:
            f.write(b"mp4")
        env = telemetry.child_env()
        with open(ai.registry._path(ai.registry._config()["ledger"]), "a") as f:
            f.write(json.dumps({"ts": "2026-01-01T00:00:00", "role": "speech", "est_cost_usd": 0.011,
                                "run_id": env.get("STUDIO_RUN_ID"), "span": env.get("STUDIO_SPAN")}) + "\n")
        return RenderResult(ok=True, video_path=video, build_dir=build, log="ok")


class FakeProbe(MediaProbe):
    name = "fake"
    report = None

    def inspect(self, path):
        return FakeProbe.report


GOOD_MEDIA = MediaReport(exists=True, duration_s=44.0, width=1080, height=1920, has_video=True, has_audio=True,
                         audio_mean_db=-18, audio_max_db=-1, silent_ratio=0.05, black_ratio=0.0, size_mb=12)


class StudioTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        ai.register_provider("fake", FakeAI)
        for port, cls in (("trends", FakeTrends), ("renderer", FakeRenderer), ("probe", FakeProbe)):
            plugins.register(port, "fake", cls)
        FakeAI.answers, FakeAI.calls = answers(), []
        FakeRenderer.calls, FakeRenderer.timeline, FakeProbe.report = 0, None, GOOD_MEDIA
        fake = {"provider": "fake", "model": "f-1"}
        ai.configure({"ledger": os.path.join(self.tmp, "usage.jsonl"), "daily_budget_usd": 100,
                      "roles": {r: dict(fake) for r in ai.registry.DEFAULTS["roles"]},
                      "prices": {"fake:f-1": {"input": 1.0, "output": 10.0}}})
        self.configure()

    def configure(self, **over):
        t = lambda p: os.path.join(self.tmp, p)
        cfg = {"adapters": {"trends": "fake", "renderer": "fake", "probe": "fake", "runtime": "registry",
                            "metrics": "jsonl"},
               "trace_exporters": [], "options": {"jsonl": {"path": t("metrics.jsonl")}},
               "voices": {"fake": {"warm": "v-warm", "authoritative": "v-auth",
                                     "energetic": "v-energy", "playful": "v-play",
                                     "storyteller": "v-story"}},
               "runs_dir": t("runs"), "memory": t("memory.jsonl"), "evolution_dir": t("evolution"), "explore_rate": 0.0}
        plugins.configure({**cfg, **over})

    def tearDown(self):
        plugins.configure({})
        ai.configure({})
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_crew(self, **kw):
        return crew.run(log=lambda *_: None, seed=1, **kw)


class CrewRunTest(StudioTestBase):
    def test_each_content_vertical_has_a_stable_host_and_voice(self):
        self.assertEqual(hosts.for_playbook("sport")["name"], "Leo Brooks")
        self.assertEqual(hosts.for_playbook("sport")["voice_id"], "v-energy")
        self.assertEqual(hosts.for_playbook("entertainment")["name"], "Nina Reyes")
        self.assertEqual(hosts.for_playbook("awe_wonder")["name"], "Amara Okafor")
        self.assertEqual(hosts.for_playbook("breaking_news")["name"], "Maya Chen")

    def test_delivered_run_is_traced_costed_and_renderer_valid(self):
        m = self.run_crew()
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        story = plugins.read_json(m["story_path"])
        self.assertEqual(story["narration"]["voice"], "v-warm")
        self.assertEqual(story["music"]["gain_db"], -24.0)          # clamped from -40
        self.assertEqual(story["narration"]["max_pause"], 1.0)      # clamped from 2.0
        self.assertIn("Character: a curious friend", story["narration"]["instructions"])
        self.assertEqual(story["beats"][0]["delivery"]["stress"], ["salt"])   # unspoken stress word dropped
        self.assertEqual(story["beats"][4]["delivery"]["pace"], "slow")
        self.assertEqual(m["target_duration_s"], 40)
        self.assertNotIn("hit", story["sound"]["roles"])            # empty sfx query dropped
        self.assertEqual(story["music"]["query"], "curious pulse light synths")  # library-searchable
        self.assertEqual(story["generated"]["archetype"], "explainer")
        self.assertEqual(story["host"]["name"], "Maya Chen")
        self.assertEqual(story["host"]["channel"], "Signal & Story")
        self.assertIn("Battery research: https://example.test/battery", story["description"])
        self.assertEqual(m["cold_viewer"]["understood"], True)
        self.assertTrue(any(s["name"] == "stage.research" for s in telemetry.load_trace(memory.run_dir(m["run_id"]))))
        self.assertTrue(os.path.exists(m["thumbnail"]))
        # 6 agent calls x $0.002 + $0.011 TTS from the renderer subprocess ledger + thumbnail
        self.assertAlmostEqual(m["cost_by_stage"]["render"], 0.011)
        self.assertAlmostEqual(m["cost_usd"], sum(m["cost_by_stage"].values()), places=6)
        names = {s["name"] for s in telemetry.load_trace(memory.run_dir(m["run_id"]))}
        self.assertTrue({"run", "stage.writing", "agent.writer", "agent.critic", "stage.render", "stage.media_qa"} <= names)
        self.assertTrue(any("not in vo order" in n for n in m["notes"]))
        self.assertTrue(os.path.exists(os.path.join(memory.run_dir(m["run_id"]), "report.md")))
        self.assertEqual(memory.runs()[-1]["status"], "delivered")
        run_dir = memory.run_dir(m["run_id"])                       # one folder holds the whole run
        for p in (m["story_path"], m["video"], m["thumbnail"]):
            self.assertEqual(os.path.dirname(p), run_dir)
        self.assertEqual(sorted(os.listdir(run_dir)), ["build", "report.md", "run.json", "story.json",
                                                       "thumbnail.png", "trace.jsonl", "video.mp4"])

    def test_silent_video_is_never_delivered(self):
        FakeProbe.report = MediaReport(**{**vars(GOOD_MEDIA), "has_audio": False, "audio_mean_db": -120,
                                          "silent_ratio": 1.0})
        m = self.run_crew()
        self.assertEqual(m["status"], "failed_qa")
        self.assertIn("media.has_audio", memory.runs()[-1]["gates_failed"])
        self.assertEqual(m["video"], os.path.join(memory.run_dir(m["run_id"]), "rejected.mp4"))
        self.assertFalse(os.path.exists(os.path.join(memory.run_dir(m["run_id"]), "video.mp4")))
        self.assertNotIn("thumbnail", m)
        self.assertNotIn("image", FakeAI.calls)
        listed = memory.folders()[0]
        self.assertEqual((listed["run_id"], listed["status"], listed["video"]), (m["run_id"], "failed_qa", m["video"]))

    def test_cold_viewer_confusion_stops_render_before_tts(self):
        FakeAI.answers["cold_viewer"] = {"understood": False, "retell": "Two unrelated headlines.",
                                          "opening_promise": "No clear topic", "ending_payoff": "",
                                          "confusion": "The viewer cannot tell what happened or why it matters."}
        m = self.run_crew()
        self.assertEqual(m["status"], "rejected_script")
        self.assertIn("script.cold_viewer", [g["gate"] for g in qa.failures(m["gates"])])
        self.assertEqual(FakeRenderer.calls, 0)

    def test_one_bounded_quality_repair_can_clear_a_cold_viewer_failure(self):
        fail = {"understood": False, "retell": "Two unrelated claims.", "opening_promise": "",
                "ending_payoff": "", "confusion": "The hook does not identify the subject."}
        pass_check = {"understood": True, "retell": "The story explains how salt batteries could lower car costs.",
                      "opening_promise": "Why salt matters for electric cars",
                      "ending_payoff": "Explains the price impact", "confusion": ""}
        FakeAI.answers["cold_viewer"] = [fail, pass_check]
        m = self.run_crew()
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertTrue(any(g["name"] == "stage.script_repair"
                            for g in telemetry.load_trace(memory.run_dir(m["run_id"]))))
        self.assertEqual(m["cold_viewer"], pass_check)

    def test_off_topic_footage_is_delivered_but_remembered_for_the_director(self):
        shot = lambda q, fit, why: {"clip": f"{q}.mp4", "query": q, "fit": fit, "why": why, "judged": "vision"}
        FakeRenderer.timeline = [{"index": 0, "shots": [shot("salt flats", 8, "white salt flats")]},
                                 {"index": 1, "shots": [shot("birthday candles", 2, "cake with candles")]}]
        m = self.run_crew()
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        gate = next(g for g in m["gates"] if g["gate"] == "footage.relevance")
        self.assertEqual((gate["ok"], gate["severity"], gate["value"]), (False, "warn", 2))
        self.assertEqual(memory.runs()[-1]["gates_warned"], ["footage.relevance"])
        self.assertEqual(memory.footage_lessons(), [{"query": "birthday candles", "fit": 2, "why": "cake with candles"}])
        prompt = director.Director().instructions(playbook=playbook.load("explainer"), lessons=memory.footage_lessons())
        self.assertIn('"birthday candles" got fit 2/10', prompt)

    def test_weak_script_stops_at_stalemate_and_is_rejected_before_any_render_spend(self):
        FakeAI.answers["review"]["scores"] = {k: 4 for k in playbook.RUBRIC}
        m = self.run_crew()
        self.assertEqual(m["status"], "rejected_script")
        self.assertEqual(m["negotiation"]["result"], "stalemate")      # a round that gained nothing ends the talk
        self.assertEqual(FakeAI.calls.count("script") + FakeAI.calls.count("revision"), 2)
        self.assertNotIn("ruling", FakeAI.calls)                         # far below the bar: no arbitration
        self.assertEqual(FakeRenderer.calls, 0)

    def test_run_budget_aborts_before_render(self):
        self.configure(run_budget_usd=0.005)
        m = self.run_crew()
        self.assertEqual(m["status"], "over_budget")
        self.assertEqual(FakeRenderer.calls, 0)

    def test_broken_trace_exporter_never_breaks_a_run(self):
        class Boom:
            def on_span_end(self, span):
                raise RuntimeError("dashboard down")
        plugins.register_exporter("boom", Boom)
        self.configure(trace_exporters=["boom"])
        m = self.run_crew(render=False)
        self.assertEqual(m["status"], "planned")
        self.assertTrue(m["export_errors"])


class WritersRoomTest(StudioTestBase):
    def review(self, score, factuality=None, **extra):
        scores = {k: score for k in playbook.RUBRIC}
        if factuality is not None:
            scores["factuality"] = factuality
        return {**answers()["review"], "scores": scores, **extra}

    def test_writer_pushes_back_critic_concedes_and_they_reach_consensus(self):
        note = {"id": "n1", "beat": 3, "criterion": "hook", "severity": "major", "problem": "drop the outlet name",
                "fix": "say 'forty percent cheaper' without Bloomberg"}
        FakeAI.answers["review"] = [self.review(6, issues=[note]),
                                    self.review(8, rulings=[{"id": "n1", "decision": "concede",
                                                             "reason": "attribution is required"}])]
        FakeAI.answers["revision"]["responses"] = [{"id": "n1", "decision": "push_back",
                                                    "reason": "the number needs its source"}]
        m = self.run_crew()
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        room = m["negotiation"]
        self.assertEqual((room["result"], room["revisions"]), ("consensus", 1))
        self.assertEqual(room["transcript"][0]["rulings"][0]["decision"], "concede")
        self.assertNotIn("ruling", FakeAI.calls)
        report = open(os.path.join(memory.run_dir(m["run_id"]), "report.md")).read()
        self.assertIn("writer push_back n1: the number needs its source", report)

    def test_clean_near_miss_goes_to_the_producer_once(self):
        self.configure(arbitration_band=1.0)
        for ruling, status in (("ship", "delivered"), ("kill", "rejected_script")):
            with self.subTest(ruling=ruling):
                FakeAI.answers, FakeAI.calls = answers(), []
                FakeAI.answers["review"] = self.review(6, factuality=8)
                FakeAI.answers["ruling"]["decision"] = ruling
                m = self.run_crew()
                self.assertEqual(m["status"], status, m.get("reason"))
                self.assertEqual(FakeAI.calls.count("ruling"), 1)
                gate = next(g for g in m["gates"] if g["gate"] == "script.critic_score")
                self.assertEqual((gate["ok"], gate["detail"].split(":")[0]), (ruling == "ship", f"producer {ruling}"))

    def test_near_miss_with_a_hard_failure_is_never_arbitrated(self):
        self.configure(arbitration_band=1.0)
        FakeAI.answers["review"] = self.review(6, factuality=8, unsupported_claims=["40% cheaper by 2027"])
        m = self.run_crew()
        self.assertEqual(m["status"], "rejected_script")
        self.assertNotIn("ruling", FakeAI.calls)

    def test_a_blocker_note_is_never_delivered_whatever_the_score(self):
        blocker = {"id": "n1", "beat": 2, "criterion": "clarity", "severity": "blocker",
                   "problem": "viewers will think the cars ship today", "fix": "say next year"}
        FakeAI.answers["review"] = self.review(9, issues=[blocker])
        m = self.run_crew()
        self.assertEqual(m["status"], "rejected_script")
        self.assertIn("script.blockers", memory.runs()[-1]["gates_failed"])

    def test_a_clean_revision_beats_a_higher_scoring_draft_with_a_hard_failure(self):
        self.configure(arbitration_band=1.0)
        FakeAI.answers["review"] = [self.review(9, unsupported_claims=["invented 2027 date"]),
                                    self.review(6, factuality=8)]
        m = self.run_crew()
        self.assertFalse(m["review"].get("unsupported_claims"))          # the clean draft is kept
        self.assertTrue(m["negotiation"]["transcript"][0]["fixed_hard_failures"])
        self.assertEqual(FakeAI.calls.count("ruling"), 1)                # and it reaches the producer
        self.assertEqual(m["status"], "delivered", m.get("reason"))

    def test_turns_are_bounded_even_when_every_round_improves(self):
        FakeAI.answers["review"] = [self.review(s) for s in (4, 5, 6, 6, 6)]
        m = self.run_crew()
        self.assertEqual(m["negotiation"]["result"], "exhausted")
        turns = sum(FakeAI.calls.count(k) for k in ("script", "revision", "review", "ruling"))
        self.assertLessEqual(turns, 2 + 2 * plugins.config()["max_revisions"] + 1)
        self.assertEqual(m["review"]["weighted"], 6.0)                # the best draft is kept


class LengthTest(StudioTestBase):
    def test_runtime_ceiling_follows_target_platforms_not_a_fixed_cap(self):
        long_video = MediaReport(**{**vars(GOOD_MEDIA), "duration_s": 120.0})
        duration = lambda: next(g for g in qa.media_gates(long_video) if g["gate"] == "media.duration")
        pb = playbook.load("explainer")
        self.assertFalse(duration()["ok"])                       # Facebook Reels API caps at 90s
        self.assertEqual(length.target(pb, 500), 84)             # 90s minus intro/outro headroom
        self.configure(target_platforms=["youtube_shorts", "instagram_reels"])
        self.assertTrue(duration()["ok"])
        self.assertEqual(length.target(pb, 500), 120)            # now the playbook range is the limit
        self.assertEqual(length.word_range(pb, 120), [255, 345])

    def test_legacy_word_range_playbook_still_loads_and_evolves(self):
        legacy = playbook.load("explainer")
        legacy["story"].pop("duration_s")
        legacy["story"]["word_range"] = [100, 150]
        legacy["story"]["wpm"] = 150
        pb = playbook.mutate(legacy, [{"path": "story.wpm", "value": 165}])
        self.assertEqual((pb["story"]["duration_s"], pb["story"]["wpm"]), ([40, 60], 165))
        self.assertNotIn("word_range", pb["story"])


class PlaybookEvolutionTest(StudioTestBase):
    def test_mutation_outside_allowlist_or_range_is_rejected(self):
        base = playbook.load("explainer")
        with self.assertRaises(playbook.PlaybookError):
            playbook.mutate(base, [{"path": "gates.min_words", "value": 1}])
        with self.assertRaises(playbook.PlaybookError):
            playbook.mutate(base, [{"path": "sound.music_gain_db", "value": 0}])
        self.assertEqual(playbook.load("explainer"), base)

    def test_evolver_proposes_valid_challenger_then_selection_promotes_it(self):
        for _ in range(3):
            self.run_crew(render=False)
        r = evolve.evolve(log=lambda *_: None)
        pb = playbook.load("explainer", playbook.status()["explainer"]["challenger"])
        self.assertIn("Open with a question the viewer cannot answer", pb["story"]["hook_patterns"])
        self.assertEqual(len(pb["evolution"]["changes"]), 1)           # the gates.* change was refused
        self.assertEqual(r["challengers"][0]["archetype"], "explainer")
        self.configure(explore_rate=1.0)
        FakeAI.answers["review"]["scores"] = {k: 9 for k in playbook.RUBRIC}
        for _ in range(3):
            self.run_crew(render=False)
        d = evolve.judge("explainer")
        self.assertEqual(d["decision"], "promoted")
        self.assertEqual(playbook.status()["explainer"]["champion"], pb["version"])

    def test_recurring_gate_failure_becomes_a_code_proposal(self):
        FakeProbe.report = MediaReport(**{**vars(GOOD_MEDIA), "has_audio": False})
        self.run_crew()
        self.run_crew()
        paths = evolve.code_proposals()
        with open([p for p in paths if "has_audio" in p][0]) as f:
            text = f.read()
        self.assertIn("Occurrences:** 2", text)
        s = economics.summary()
        self.assertEqual(s["delivered"], 0)
        self.assertEqual(s["waste_usd"], s["total_usd"])


class CodeEvolutionTest(StudioTestBase):
    """The engineer works on a throwaway mini repo with a known bug: add() subtracts."""
    FIX = {"kind": "fix", "path": "pkg/mathx.py", "find": "return a - b", "replace": "return a + b"}
    TEST = {"kind": "test", "path": "tests/test_evolved_add.py", "find": "",
            "replace": "import unittest\nfrom pkg.mathx import add\n\n\nclass T(unittest.TestCase):\n"
                       "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n"}

    def setUp(self):
        super().setUp()
        self.repo = os.path.join(self.tmp, "repo")
        for rel, text in {"pkg/__init__.py": "", "pkg/mathx.py": "def add(a, b):\n    return a - b\n",
                          "pkg/guard.py": "", "tests/test_existing.py":
                          "import unittest\nfrom pkg.mathx import add\n\n\nclass T(unittest.TestCase):\n"
                          "    def test_zero(self):\n        self.assertEqual(add(0, 0), 0)\n"}.items():
            engineer._write(os.path.join(self.repo, rel), text)
        self.configure(code_evolution={"root": self.repo, "allowed_paths": ["pkg/"], "protected_paths": ["pkg/guard.py"],
                                       "sandbox_include": ["pkg", "tests"], "max_turns": 2})
        self.proposal = os.path.join(self.tmp, "evolution", "proposals", "add.md")
        engineer._write(self.proposal, "# Proposal: recurring `error:math`\n\nTotals are wrong. See pkg/mathx.py\n")

    def patch_with(self, *edits):
        FakeAI.answers["code_patch"] = {"summary": "s", "root_cause": "r", "risk": "low", "need_files": [],
                                        "give_up": False, "edits": [dict(e) for e in edits]}
        return engineer.fix(self.proposal, log=lambda *_: None)

    def read(self, rel):
        return engineer._read(os.path.join(self.repo, rel))

    def test_patch_is_proven_red_to_green_in_sandbox_and_applied_only_on_request(self):
        rec = self.patch_with(self.FIX, self.TEST)
        self.assertEqual(rec["status"], "validated")
        self.assertFalse(rec["validation"]["red"][0]["ok"])
        self.assertTrue(rec["validation"]["green"][0]["ok"] and rec["validation"]["suite"]["ok"])
        self.assertIn("return a - b", self.read("pkg/mathx.py"))
        self.assertFalse(os.path.exists(os.path.join(self.repo, "tests/test_evolved_add.py")))
        self.assertEqual(engineer.apply(rec["id"], log=lambda *_: None)["status"], "applied")
        self.assertIn("return a + b", self.read("pkg/mathx.py"))
        self.assertTrue(os.path.exists(os.path.join(self.repo, "tests/test_evolved_add.py")))

    def test_patches_outside_bounds_or_without_a_reproducing_test_are_never_validated(self):
        cfg = engineer.settings()
        for bad in ({**self.FIX, "path": "pkg/guard.py", "find": ""}, {**self.FIX, "path": "../pkg/mathx.py"},
                    {**self.FIX, "path": "other/x.py", "find": ""},
                    {**self.TEST, "path": "tests/test_existing.py"}, {**self.FIX, "find": "not in file"}):
            with self.assertRaises(engineer.PatchError):
                engineer.build_patch([bad, self.TEST] if bad["kind"] == "fix" else [self.FIX, bad], cfg)
        with self.assertRaises(engineer.PatchError):
            engineer.build_patch([self.FIX], cfg)
        weak = {**self.TEST, "replace": self.TEST["replace"].replace("add(2, 3), 5", "add(0, 0), 0")}
        rec = self.patch_with(self.FIX, weak)
        self.assertEqual(rec["status"], "failed")
        self.assertIn("does not reproduce", rec["attempts"][-1]["problems"][0])
        self.assertEqual(FakeAI.calls.count("code_patch"), 2)
        with self.assertRaises(engineer.PatchError):
            engineer.apply(rec["id"])

    def test_apply_refuses_stale_patches_and_rolls_back_when_the_suite_fails(self):
        rec = self.patch_with(self.FIX, self.TEST)
        engineer._write(os.path.join(self.repo, "tests/test_pinned.py"),
                        "import unittest\nfrom pkg.mathx import add\n\n\nclass T(unittest.TestCase):\n"
                        "    def test_pinned(self):\n        self.assertEqual(add(2, 3), -1)\n")
        self.assertEqual(engineer.apply(rec["id"], log=lambda *_: None)["status"], "rolled_back")
        self.assertIn("return a - b", self.read("pkg/mathx.py"))
        self.assertFalse(os.path.exists(os.path.join(self.repo, "tests/test_evolved_add.py")))
        os.remove(os.path.join(self.repo, "tests/test_pinned.py"))
        rec = self.patch_with(self.FIX, self.TEST)
        self.assertEqual(rec["status"], "validated")
        engineer._write(os.path.join(self.repo, "pkg/mathx.py"), "def add(a, b):\n    return b - a\n")
        with self.assertRaisesRegex(engineer.PatchError, "changed since"):
            engineer.apply(rec["id"])


class DirectorTest(unittest.TestCase):
    def test_chart_without_data_and_unspoken_cues_are_dropped(self):
        pb = playbook.load("explainer")
        beats = [{"kind": "text", "vo": "Prices rose sharply this year and then fell again in the spring"}]
        plan = {"beats": [{"index": 0, "kind": "chart", "shots": [{"query": "a", "at": ""}, {"query": "c", "at": "fell again"},
                                                                  {"query": "b", "at": "rose sharply"}],
                           "captions": True, "emphasis": ["not spoken"], "pause_before": 3}]}
        out, notes = director.apply(beats, plan, pb, has_chart=False)
        self.assertEqual(out[0]["kind"], "text")
        self.assertEqual([s["query"] for s in out[0]["shots"]], ["a", "c"])
        self.assertNotIn("emphasis", out[0])
        self.assertNotIn("pause_before", out[0])
        self.assertTrue(any("chart dropped" in n for n in notes))


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
class FFmpegProbeTest(unittest.TestCase):
    def test_probe_tells_silent_from_narrated_video(self):
        from shorts.studio.adapters.ffmpeg_probe import FFmpegProbe
        with tempfile.TemporaryDirectory() as d:
            def make(name, audio):
                path = os.path.join(d, name)
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=108x192:d=3",
                                "-f", "lavfi", "-i", audio, "-shortest", "-c:v", "libx264", "-c:a", "aac", path],
                               check=True)
                return FFmpegProbe().inspect(path)
            loud = make("tone.mp4", "sine=frequency=440:duration=3")
            silent = make("silent.mp4", "anullsrc=r=48000:cl=mono")
        self.assertTrue(loud.has_audio and loud.has_video)
        self.assertGreater(loud.audio_mean_db, -40)
        self.assertLess(loud.silent_ratio, 0.2)
        self.assertGreater(silent.silent_ratio, 0.9)
        self.assertFalse(qa.passed(qa.media_gates(silent)))


if __name__ == "__main__":
    unittest.main()
