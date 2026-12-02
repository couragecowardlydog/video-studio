"""Studio crew tests. Every vendor is replaced through the same ports/registries production uses,
which is itself the proof that vendors are swappable."""
import copy
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

from shorts import ai, telemetry
from shorts.studio import crew, economics, engineer, evolve, hosts, lean, length, memory, playbook, plugins, qa
from shorts.studio import questions as viewer_questions
from shorts.studio.ports import (AgentResult, AgentRuntime, MediaProbe, MediaReport, Narrator, Publisher, PublishResult,
                                 Renderer, RenderResult, Trend, TrendSource, VoiceTrack)
from shorts.studio.newsroom import stages
from shorts.studio.adapters.registry_runtime import RegistryRuntime
from shorts.studio.team import director, script

HEADLINES = [{"title": "Carmaker to ship sodium-ion battery cars next year", "source": "Reuters", "date": "Nov 20, 2026"},
             {"title": "Sodium packs could cost 40% less than lithium", "source": "Bloomberg", "date": "Nov 21, 2026"}]

SCRIPT = {"title": "Salt batteries are coming", "description": "Sources: Reuters, Bloomberg #batteries #ev",
          "beats": [
              {"kind": "hook", "vo": "Your phone battery is about to get a strange new rival, and it is made of ordinary salt.",
               "text": "A battery made of salt?", "queries": ["salt crystals macro"]},
              {"kind": "title", "vo": "I'm Maya Chen, for Signal and Story. Sodium batteries are coming.",
               "text": "Sodium batteries are coming"},
              {"kind": "text", "vo": "Reuters reports a major carmaker will ship cars with sodium ion packs next year, "
                                     "cutting costs for buyers in Europe and Asia.", "queries": ["electric car factory"]},
              {"kind": "stat", "vo": "Analysts at Bloomberg say these packs could cost about forty percent less than lithium cells.",
               "value": "40%", "value_cue": "forty percent less", "label": "cheaper than lithium", "source": "Bloomberg",
               "fact_ids": ["F2"]},
              {"kind": "text", "turn": True, "vo": "But here is the twist. Sodium is heavier, so for now the first wave "
                                                   "will power city cars and home storage, not long road trips."},
              {"kind": "end", "vo": "Would you buy a cheaper car with a shorter range? Tell me below.",
               "cta": "What do you think? Comment below.", "cta_cue": "Tell me below"}]}

GOOD_SCORES = {k: 8 for k in playbook.RUBRIC}


def answers():
    return {
        "brief": {"topic": "sodium batteries", "archetype": "explainer", "angle": "salt could undercut lithium",
                  "audience_value": "understand the next battery", "emotion": "curiosity", "why_now": "first cars ship",
                  "headline_ids": [0, 1], "suitability": 8, "risks": [], "ticker": "",
                  "skip": False},
        "dossier": {"facts": [{"claim": "A carmaker will ship sodium-ion cars next year", "figure": "",
                               "comparison": "", "kind": "context", "source": "Reuters",
                               "url": "https://example.test/battery", "date": "Nov 20, 2026", "confidence": "reported"},
                              {"claim": "Sodium packs could cost 40% less than lithium", "figure": "40%",
                               "comparison": "", "kind": "number", "source": "Bloomberg",
                               "url": "https://not-a-research-source.test", "date": "Nov 21, 2026",
                               "confidence": "estimate"},
                              {"claim": "", "figure": "", "comparison": "", "kind": "context", "source": "",
                               "url": "", "date": "", "confidence": "reported"}],
                    "surprise": "Salt could undercut lithium", "human_stake": "cheaper cars",
                    "viewer_relevance": "next car purchase", "open_questions": [], "visual_world": ["salt crystals"]},
        "treatment": {"logline": "Salt batteries could make EVs cheaper", "central_question": "Why salt?",
                      "surprise": "40% cheaper", "viewer_stakes": "price of your next car",
                      "subscribe_promise": "the cost numbers behind the headline", "runtime_reason": "four facts",
                      "beats": [{"purpose": "hook", "point": "salt rival", "fact_ids": [], "seconds": 4, "visual": "salt"},
                                {"purpose": "setup", "point": "who ships", "fact_ids": ["F1"], "seconds": 15, "visual": "car"},
                                {"purpose": "evidence", "point": "cost", "fact_ids": ["F2", "F9"], "seconds": 18,
                                 "visual": "stat card"},
                                {"purpose": "turn", "point": "heavier", "fact_ids": [], "seconds": 20, "visual": "city car"},
                                {"purpose": "question", "point": "would you buy", "fact_ids": [], "seconds": 10,
                                 "visual": "driver"}]},
        "script": copy.deepcopy(SCRIPT),
        "review": {"scores": dict(GOOD_SCORES), "issues": [], "rulings": [], "unsupported_claims": [],
                   "strongest_moment": "turn", "ship_condition": "", "summary": "solid"},
        "cold_viewer": {"understood": True, "retell": "A sodium battery could make electric cars cheaper.",
                        "opening_promise": "Why salt could matter for cars", "ending_payoff": "Explains the price impact",
                        "confusion": "", "number": "batteries could cost a fifth less"},
        "revision": {"responses": [{"id": "n1", "decision": "accept", "reason": ""}], "angle": "salt vs lithium",
                     "script": copy.deepcopy(SCRIPT)},
        "publication": {"title": "Salt batteries could make electric cars 40% cheaper",
                        "lines": ["A carmaker will ship sodium-ion cars next year.",
                                  "Sodium packs could cost 40% less than lithium cells.",
                                  "The catch: they are heavier, so city cars come first."],
                        "question": "Would you trade range for a cheaper electric car?",
                        "hashtags": ["#News", "Batteries", "fyp", "Electric Cars", "viral", "Sodium"], "place": ""},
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
    answers, calls, systems = {}, [], {}

    def generate(self, model, prompt, **kw):
        FakeAI.calls.append(kw.get("schema_name"))
        FakeAI.systems[kw.get("schema_name")] = kw.get("system", "")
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

    def extract(self, model, urls, **kwargs):
        return ai.base.ExtractResult(pages=[ai.base.Page(url=u, content="Sodium cells cost 30% less.") for u in urls],
                                     failed=[])

    def search(self, model, query, **kwargs):
        return ai.SearchResult(answer="Sodium batteries use sodium instead of lithium; researchers report lower-cost materials.",
                               sources=[ai.Source("https://example.test/battery", "Battery research")],
                               queries=["sodium battery cost"], usage=ai.Usage(input_tokens=100, search_calls=1))


class ScriptedRuntime(AgentRuntime):
    """Plays each agent from a script that really invokes the spec's tools, like the SDK's tool loop."""
    name = "scripted"
    scripts, specs = {}, []

    def run(self, spec, prompt):
        ScriptedRuntime.specs.append(spec)
        return AgentResult(data=ScriptedRuntime.scripts[spec.name]({t.name: t for t in spec.tools}, prompt))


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


class FakeNarrator(Narrator):
    """Records nothing; returns measured-looking timings (2.5 words/s) for every line."""
    name = "fake"
    stories, ok, word_s = [], True, 0.4

    def record(self, story, build_dir):
        FakeNarrator.stories.append(story)
        if not FakeNarrator.ok:
            return VoiceTrack(ok=False, log="TTS failed: provider down")
        onsets, lines, t = [], [], 0.0
        for b in story["beats"]:
            onsets.append(round(t, 2))
            row = []
            for w in b["vo"].split():
                row.append({"text": w, "s": round(t, 2), "e": round(t + FakeNarrator.word_s, 2)})
                t += FakeNarrator.word_s
            lines.append(row)
            t += 0.3
        return VoiceTrack(ok=True, audio_path=os.path.join(build_dir, "vo.wav"), onsets=onsets, lines=lines,
                          speech_end=round(t, 2))


class FakePublisher(Publisher):
    """Records what would be posted; can be told to refuse."""
    name = "fake"
    posts, problems, outcome = [], [], None

    def preflight(self):
        return {"problems": list(FakePublisher.problems), "warnings": []}

    def publish(self, video_path, meta, draft=False):
        FakePublisher.posts.append({**meta, "video": video_path, "draft": draft})
        if FakePublisher.outcome:
            return FakePublisher.outcome
        return PublishResult(True, "draft" if draft else "published", post_id=f"p{len(FakePublisher.posts)}",
                             url=f"https://fb.test/reel/p{len(FakePublisher.posts)}", format="reel")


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
        for port, cls in (("trends", FakeTrends), ("renderer", FakeRenderer), ("probe", FakeProbe),
                          ("narrator", FakeNarrator), ("publisher", FakePublisher)):
            plugins.register(port, "fake", cls)
        FakeAI.answers, FakeAI.calls = answers(), []
        FakeNarrator.stories, FakeNarrator.ok, FakeNarrator.word_s = [], True, 0.4
        FakePublisher.posts, FakePublisher.problems, FakePublisher.outcome = [], [], None
        FakeRenderer.calls, FakeRenderer.timeline, FakeProbe.report = 0, None, GOOD_MEDIA
        fake = {"provider": "fake", "model": "f-1"}
        ai.configure({"ledger": os.path.join(self.tmp, "usage.jsonl"), "daily_budget_usd": 100,
                      "roles": {r: dict(fake) for r in ai.registry.DEFAULTS["roles"]},
                      "prices": {"fake:f-1": {"input": 1.0, "output": 10.0}}})
        self.configure()

    def configure(self, **over):
        t = lambda p: os.path.join(self.tmp, p)
        cfg = {"adapters": {"trends": "fake", "renderer": "fake", "probe": "fake", "runtime": "registry",
                            "metrics": "jsonl", "narrator": "fake", "publisher": "fake"},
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
    def test_render_retries_import_only_new_subprocess_usage(self):
        run_id, rows, seen = "render-retry", [], 0
        tracer = telemetry.Tracer(self.tmp, run_id)
        with mock.patch.object(ai.registry, "ledger_rows", side_effect=lambda _: list(rows)):
            with tracer:
                with tracer.span("stage.render"):
                    rows.append({"span": "stage.render", "est_cost_usd": 0.007751})
                    seen = stages._capture_render_usage(tracer, run_id, seen)
                with tracer.span("stage.render"):
                    rows.append({"span": "stage.render", "est_cost_usd": 0.011186})
                    seen = stages._capture_render_usage(tracer, run_id, seen)

        self.assertEqual(seen, 2)
        self.assertAlmostEqual(tracer.cost_usd, 0.018937)
        self.assertEqual([s["cost_usd"] for s in tracer.spans if s["name"] == "stage.render"],
                         [0.007751, 0.011186])

    def test_work_billed_to_a_nested_run_counts_for_the_video_that_asked_for_it(self):
        outer = telemetry.Tracer(os.path.join(self.tmp, "video"), "video-1")
        with outer, outer.span("stage.graphics_build"):
            inner = telemetry.Tracer(os.path.join(self.tmp, "patch"), "patch-1")
            with inner, inner.span("code.turn"):
                self.assertEqual((telemetry.current_run_id(), telemetry.root_run_id()), ("patch-1", "video-1"))
                ai.registry._record("code", "fake", "f-1", "generate", ai.Usage(input_tokens=1000, requests=3))
        row = ai.registry.ledger_rows("video-1", root=True)[0]
        self.assertEqual((row["run_id"], row["root_run_id"], row["requests"]), ("patch-1", "video-1", 3))
        self.assertAlmostEqual(outer.cost_usd, 0.001)
        self.assertEqual((outer.requests, inner.requests), (3, 3))

    def test_cost_by_stage_is_exclusive_and_sums_to_the_run_total(self):
        tracer = telemetry.Tracer(os.path.join(self.tmp, "run"), "r1")
        usage = lambda: ai.registry._record("fast", "fake", "f-1", "generate", ai.Usage(input_tokens=1000))  # noqa: E731
        with tracer:
            with tracer.span("run"):
                with tracer.span("tool.write_script"):          # orchestration that is not a stage
                    usage()
                    with tracer.span("stage.writing"):
                        with tracer.span("agent.writer"):
                            usage()
                        with tracer.span("stage.script_repair"):    # a stage nested in a stage
                            usage()
            usage()                                           # a call outside every span
        by_stage = telemetry.cost_by_stage(tracer.spans, tracer.cost_usd)
        self.assertEqual(by_stage, {"overhead": 0.002, "writing": 0.001, "script_repair": 0.001})
        self.assertAlmostEqual(sum(by_stage.values()), tracer.cost_usd)

    def test_first_pass_yield_counts_only_runs_delivered_without_repeated_steps(self):
        clean = {"script_repairs": 0, "follow_up_research": 0, "template_builds": 0, "voice_takes": 1, "renders": 1,
                 "direction_runs": 1}
        runs = [{"run_id": "a", "status": "delivered", "cost_usd": 0.5, "rework": clean},
                {"run_id": "b", "status": "delivered", "cost_usd": 1.0, "rework": {**clean, "voice_takes": 2}},
                {"run_id": "c", "status": "killed", "cost_usd": 2.0, "rework": clean,
                 "cost_by_stage": {"script_repair": 0.5, "overhead": 0.2}},
                {"run_id": "old", "status": "delivered", "cost_usd": 3.0}]       # recorded before rework was measured
        s = economics.summary(runs)
        self.assertEqual(s["first_pass_yield"], round(1 / 3, 4))
        self.assertEqual(s["waste"], {"undelivered_runs_usd": 2.0, "rework_stages_usd": 0.5, "overhead_usd": 0.2})
        self.assertEqual(s["usd_per_delivered"], round(6.5 / 3, 4))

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
        self.assertEqual(m["target_duration_s"], 67)                 # the treatment's beats, not a playbook quota
        self.assertEqual(m["treatment"]["beats"][2]["fact_ids"], ["F2"])   # unknown fact id dropped
        self.assertEqual([f["id"] for f in m["research"]["dossier"]["facts"]], ["F1", "F2"])
        self.assertEqual(m["research"]["dossier"]["facts"][1]["url"], "")  # url not among research sources
        self.assertEqual(len(m["research"]["desks"]), 5)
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
        self.assertEqual(sorted(os.listdir(run_dir)), ["board.json", "build", "report.md", "run.json", "story.json",
                                                       "thumbnail.png", "trace.jsonl", "video.mp4"])

    def test_a_daily_edition_run_is_recorded_and_kept_to_its_runtime_window(self):
        from shorts.studio import team
        seen = []
        real = team.story_editor.StoryEditor.instructions
        other_news = {"product recall warning": [{"title": "Egg recall widens to 12 states - CBS News",
                                                  "source": "CBS News", "date": "Dec 1, 2026"}],
                      "flight delays travel": [{"title": "Storm grounds flights at three hubs - Reuters",
                                                "source": "Reuters", "date": "Dec 1, 2026"}]}
        with mock.patch.object(team.story_editor.StoryEditor, "instructions",
                               lambda me, **kw: seen.append(real(me, **kw)) or seen[-1]), \
                mock.patch.object(FakeTrends, "coverage", lambda me, topic, region: other_news.get(topic, HEADLINES)):
            m = self.run_crew(edition={"slug": "us-morning", "date": "2026-12-01"})
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertEqual(m["edition"], {"slug": "us-morning", "date": "2026-12-01"})
        self.assertEqual(memory.manifest(m["run_id"])["edition"]["slug"], "us-morning")
        self.assertEqual(m["brief"]["edition"]["runtime_s"], [75, 90])
        self.assertEqual(m["target_duration_s"], 75)                 # the 67 s treatment, lifted to the slot
        self.assertIn("daily Morning Briefing", seen[-1])
        self.assertIsNone(plugins.config().get("edition"))
        # A rundown: the other searches' top headlines are the quick hits, cited as what their outlet reported.
        self.assertEqual([h["title"] for h in m["brief"]["rundown"]],
                         ["Egg recall widens to 12 states", "Storm grounds flights at three hubs"])
        self.assertIn("CBS News reports: Egg recall widens to 12 states",
                      [f["claim"] for f in m["research"]["dossier"]["facts"] if f.get("quick_hit")])
        self.assertIn("news rundown", seen[-1])
        self.assertIn("BY THE NUMBERS", seen[-1])                   # the morning's own segment
        with open(m["story_path"]) as f:
            story = json.load(f)
        self.assertEqual(story["theme"], "news_morning")
        self.assertEqual(story["edition"], {"slug": "us-morning", "label": "Morning Brief", "dateline": "TUE, DEC 1",
                                            "stories": ["sodium batteries"]})
        self.assertEqual(story["beats"][0]["story"], 0)              # the open carries no strap
        self.assertEqual({b["story"] for b in story["beats"][1:-1]}, {1})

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
        FakeAI.answers["cold_viewer"] = [fail, fail, pass_check]       # a majority misreads the first draft
        m = self.run_crew()
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertTrue(any(g["name"] == "stage.script_repair"
                            for g in telemetry.load_trace(memory.run_dir(m["run_id"]))))
        self.assertEqual(m["cold_viewer"], {**pass_check, "readings": "1/1 clear", "unanswered": [],
                                            "unspoken_figures": {}})

    def test_one_misreading_is_outvoted_without_a_repair(self):
        good = FakeAI.answers["cold_viewer"]
        misread = {**good, "understood": False, "confusion": "It never says what happened on Wednesday."}
        FakeAI.answers["cold_viewer"] = [misread, good, good]
        m = self.run_crew()
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertEqual(m["cold_viewer"]["readings"], "2/3 clear")
        self.assertFalse(any(g["name"] == "stage.script_repair"
                             for g in telemetry.load_trace(memory.run_dir(m["run_id"]))))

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


class NewsroomOrderTest(StudioTestBase):
    def test_pictures_are_cut_to_the_recorded_track_which_the_render_reuses(self):
        m = self.run_crew()
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        order = [s["name"] for s in telemetry.load_trace(memory.run_dir(m["run_id"])) if s["name"].startswith("stage.")]
        for before, after in (("stage.research", "stage.fact_desk"), ("stage.fact_desk", "stage.treatment"),
                              ("stage.treatment", "stage.writing"), ("stage.sound", "stage.voice_track"),
                              ("stage.voice_track", "stage.direction"), ("stage.direction", "stage.render")):
            self.assertLess(order.index(before), order.index(after))
        story = plugins.read_json(m["story_path"])
        track = FakeNarrator.stories[0]
        self.assertEqual(track["narration"], story["narration"])          # same TTS request -> cached take
        self.assertEqual([(b["vo"], b.get("delivery")) for b in track["beats"]],
                         [(b["vo"], b.get("delivery")) for b in story["beats"]])
        self.assertEqual(len(m["voice_track"]["beat_seconds"]), len(story["beats"]))

    def test_failed_voice_track_stops_before_any_footage_or_render_spend(self):
        FakeNarrator.ok = False
        m = self.run_crew()
        self.assertEqual(m["status"], "failed_voice")
        self.assertNotIn("edit_plan", FakeAI.calls)
        self.assertEqual(FakeRenderer.calls, 0)

    def test_shot_count_follows_the_measured_line_not_a_fixed_cap(self):
        pb = playbook.load("explainer")                      # avg shot 2.4s, legacy cap 3 shots per beat
        vo = " ".join(f"w{i}" for i in range(30))
        plan = {"beats": [{"index": 0, "kind": "text", "shots": [{"query": f"q{k}", "at": f"w{k * 6}" if k else ""}
                                                             for k in range(5)]}]}
        shots = lambda seconds: len(director.apply([{"kind": "text", "vo": vo}], plan, pb, seconds=seconds)[0][0]["shots"])
        self.assertEqual(shots([12.0]), 5)
        self.assertEqual(shots([3.0]), 2)
        self.assertEqual(shots(None), 3)

    def test_a_viewer_who_would_not_follow_gets_one_repair_then_the_script_is_rejected(self):
        FakeAI.answers["cold_viewer"] = {**FakeAI.answers["cold_viewer"], "worth_following": False,
                                          "learned": "", "why": "Generic shopping tips; nothing I didn't know."}
        m = self.run_crew()
        self.assertEqual(m["status"], "rejected_script")
        self.assertIn("script.cold_viewer", [g["gate"] for g in qa.failures(m["gates"])])
        self.assertEqual(FakeAI.calls.count("cold_viewer"), 4)          # 2 failed readings per check, one repair
        self.assertEqual(FakeNarrator.stories, [])

    def test_stat_beats_must_cite_a_real_dossier_fact(self):
        beats = copy.deepcopy(SCRIPT["beats"])
        self.assertEqual(script.lint(beats, [1, 999], facts={"F1", "F2"}), [])
        beats[3]["fact_ids"] = []
        beats[2]["fact_ids"] = ["F7"]
        problems = script.lint(beats, [1, 999], facts={"F1", "F2"})
        self.assertTrue(any("beat 3: stat beat must cite" in p for p in problems))
        self.assertTrue(any("beat 2: cites fact ids not in the dossier ['F7']" in p for p in problems))

    def test_research_caveats_read_aloud_are_sent_back(self):
        # The parade script read the dossier's scope notes to the viewer: "Those aren't counts of people affected."
        beats = [{"kind": "hook", "vo": "The parade moves to Saturday."},
                 {"kind": "text", "vo": "Those aren't counts of people affected, and the reported route is shorter."},
                 {"kind": "end", "vo": "Will you still go?"}]
        self.assertTrue(any("beat 1" in p and "aloud" in p for p in script.lint(beats)))
        beats[1]["vo"] = "Three and a half million people usually line the route."
        self.assertFalse(any("aloud" in p for p in script.lint(beats)))

    def test_a_wire_log_script_that_narrates_who_reported_what_is_sent_back(self):
        lines = ["Fallen netting shut the bridge both ways.",
                 "Six A B C reported that drivers were advised to take another route.",
                 "But according to Six A B C, the work had called for lane closures.",
                 "The port authority told CBS Philadelphia that high winds loosened equipment.",
                 "By CBS Philadelphia's morning update, emergency repairs were underway.",
                 "Which crossing did you use instead?"]
        beats = [{"kind": "hook" if i == 0 else "end" if i == len(lines) - 1 else "text", "vo": vo,
                  "turn": i == 3} for i, vo in enumerate(lines)]
        self.assertTrue(any("narrate who reported what" in p for p in script.lint(beats)))
        beats[1]["vo"] = "Drivers had to find another route."
        beats[2]["vo"] = "The work had only called for lane closures."
        self.assertEqual(script.lint(beats), [])

    def test_a_cold_viewer_who_remembers_no_number_fails_the_gate(self):
        cold = FakeAI.answers["cold_viewer"]
        self.assertTrue(qa.cold_viewer_passes(cold))
        self.assertFalse(qa.cold_viewer_passes({**cold, "number": ""}))

    def test_host_signs_on_after_the_hook_never_instead_of_it(self):
        host = {"name": "Maya Chen", "channel": "Signal & Story",
                "sign_on": {"placement": "after_hook", "line": "I'm Maya Chen, for Signal and Story."}}
        beats = copy.deepcopy(SCRIPT["beats"])
        self.assertEqual(script.sign_on_issue(beats, host), "")
        beats[0]["vo"] = "I'm Maya Chen, for Signal and Story. Salt could replace lithium."
        self.assertIn("first sentence is the host introduction", script.sign_on_issue(beats, host))
        beats[0]["vo"], beats[1]["vo"] = SCRIPT["beats"][0]["vo"], "Sodium batteries are coming."
        self.assertIn("never introduces themselves", script.sign_on_issue(beats, host))
        self.assertEqual(script.sign_on_issue(beats, {**host, "sign_on": {"placement": "off"}}), "")

    def test_fact_desk_answers_follow_the_renumbered_facts(self):
        from shorts.studio.team import fact_desk
        raw = {"facts": [{"claim": ""}, {"claim": "The bridge carried 15.1M vehicles in 2024"}],
               "answers": [{"id": "who", "answer": "About 41,000 vehicles a day", "fact_ids": ["F2"]},
                           {"id": "why", "answer": "Wind, probably", "fact_ids": ["F9"]},
                           {"id": "invented", "answer": "x", "fact_ids": ["F2"]}],
               "connections": ["F2 -> F2: scale is why the closure mattered"]}
        dossier = fact_desk.clean(raw, {"sources": []})
        self.assertEqual(dossier["answers"], [{"id": "who", "answer": "About 41,000 vehicles a day", "fact_ids": ["F1"]},
                                              {"id": "why", "answer": "", "fact_ids": []}])
        self.assertEqual(dossier["connections"], ["F1 -> F1: scale is why the closure mattered"])

    def test_a_script_that_leaves_an_answerable_viewer_question_unanswered_is_rejected(self):
        FakeAI.answers["dossier"]["answers"] = [{"id": "what", "answer": "Cars will use sodium-ion packs",
                                                 "fact_ids": ["F1"]}]
        FakeAI.answers["cold_viewer"] = {**FakeAI.answers["cold_viewer"], "answers": [{"id": "what", "heard": ""}]}
        m = self.run_crew()
        self.assertEqual(m["status"], "rejected_script")
        gate = next(g for g in m["gates"] if g["gate"] == "script.cold_viewer")
        self.assertFalse(gate["ok"])
        self.assertIn("viewer's questions: what", gate["detail"])
        self.assertEqual(FakeAI.calls.count("cold_viewer"), 2)          # one bounded repair, then rejected
        self.assertEqual(FakeNarrator.stories, [])

    def test_a_how_many_answer_must_speak_every_researched_figure(self):
        # The parade script named 11,000 participants but dropped 3.5 million spectators and 34.3M viewers.
        FakeAI.answers["dossier"]["facts"][0]["figure"] = "about 2 million cars a year"
        FakeAI.answers["dossier"]["answers"] = [{"id": "scale", "answer": "40% cheaper, on 2 million cars a year",
                                                 "fact_ids": ["F1", "F2"]}]
        m = self.run_crew()
        self.assertEqual(m["status"], "rejected_script")
        gate = next(g for g in m["gates"] if g["gate"] == "script.cold_viewer")
        self.assertIn("'scale' leaves out the researched numbers about 2 million cars a year", gate["detail"])
        self.assertEqual(m["cold_viewer"]["unspoken_figures"], {"scale": ["about 2 million cars a year"]})
        self.assertEqual(FakeAI.calls.count("cold_viewer"), 2)          # one bounded repair, then rejected

    def test_every_agent_is_told_todays_date(self):
        # Without it the critic held a same-day story as an unverifiable "future-dated report".
        import datetime
        self.run_crew()
        today = datetime.date.today()
        for name in ("brief", "dossier", "treatment", "script", "review", "cold_viewer"):
            self.assertTrue(FakeAI.systems[name].startswith(f"Today is {today:%A, %B} {today.day}, {today.year}."), name)

    def test_a_figure_list_on_a_stat_card_or_graphic_counts_as_told(self):
        from shorts.studio import questions
        asked = [{"id": "who", "ask": "How many?", "required": True, "figures": True}]
        dossier = {"facts": [{"figure": "3.5 million spectators"}, {"figure": "34.3 million viewers"}],
                   "answers": [{"id": "who", "answer": "Spectators and viewers", "fact_ids": ["F1", "F2"]}]}
        script = {"beats": [{"vo": "Millions line the route.", "kind": "stat", "value": "3.5M", "label": "on the route"},
                            {"vo": "Even more watch at home.", "kind": "graphic",
                             "graphic": {"template": "counter", "items": [{"label": "TV viewers", "value": 34.3,
                                                                           "display": "34.3M"}]}}]}
        self.assertEqual(questions.unspoken_figures(asked, dossier, script), {})

    def test_spoken_figures_answer_the_how_many_question(self):
        from shorts.studio import questions
        asked = [{"id": "who", "ask": "Who is affected, and how many?", "required": True, "figures": True}]
        dossier = {"facts": [{"figure": "more than 3.5 million spectators"}, {"figure": "34.3 million viewers in 2025"}],
                   "answers": [{"id": "who", "answer": "Spectators and viewers", "fact_ids": ["F1", "F2"]}]}
        script = {"beats": [{"vo": "More than three and a half million people line the route."},
                            {"vo": "In twenty twenty-five, about 34 million watched on TV."}]}
        self.assertEqual(questions.unspoken_figures(asked, dossier, script), {})
        script["beats"][1]["vo"] = "In twenty twenty-five, millions more watched on TV."
        self.assertEqual(questions.unspoken_figures(asked, dossier, script), {"who": ["34.3 million viewers in 2025"]})


class WritersRoomTest(StudioTestBase):
    def review(self, score, factuality=None, **extra):
        scores = {k: score for k in playbook.RUBRIC}
        if factuality is not None:
            scores["factuality"] = factuality
        return {**answers()["review"], "scores": scores, **extra}

    def test_lower_unattended_score_bar_ships_clean_scripts_but_keeps_hard_gates(self):
        self.configure(min_critic_score=5, max_revisions=0)
        for score, claims, status in ((4, [], "rejected_script"), (5, [], "delivered"),
                                      (5, ["invented claim"], "rejected_script")):
            with self.subTest(score=score, claims=claims):
                FakeAI.answers, FakeAI.calls = answers(), []
                FakeAI.answers["review"] = self.review(score, unsupported_claims=claims)
                m = self.run_crew()
                self.assertEqual(m["status"], status, m.get("reason"))
                self.assertNotIn("revision", FakeAI.calls)
                if claims:
                    self.assertIn("script.factuality", memory.runs()[-1]["gates_failed"])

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
    def test_story_length_is_never_clamped_or_blocked_only_advised(self):
        pb = playbook.load("explainer")
        self.assertEqual([length.target(pb, s) for s in (9, 53, 67, 81, 140, 500)], [9, 53, 67, 81, 140, 500])
        long_video = MediaReport(**{**vars(GOOD_MEDIA), "duration_s": 120.0})
        gates = qa.media_gates(long_video)
        duration = next(g for g in gates if g["gate"] == "media.duration")
        self.assertEqual((duration["ok"], duration["severity"]), (False, "warn"))
        self.assertIn("facebook_reels", duration["detail"])               # says where it can't be auto-published
        self.assertNotIn("media.duration", [g["gate"] for g in qa.failures(gates)])

    def test_long_measured_voice_track_still_goes_to_the_picture_edit(self):
        FakeNarrator.word_s = 3.0                     # read far slower than the treatment estimated
        m = self.run_crew()
        track = next(g for g in m["gates"] if g["gate"] == "track.duration")
        self.assertEqual(track["severity"], "warn")
        self.assertNotIn("track.duration", [g["gate"] for g in qa.failures(m["gates"])])
        self.assertIn("edit_plan", FakeAI.calls)
        self.assertEqual(FakeRenderer.calls, 1)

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


class LeanLineTest(StudioTestBase):
    """The standard-work line: one pass per step, a script gate before any voice/render spend, resumable."""

    def lean_run(self):
        return self.run_crew(mode="lean")

    def test_line_stops_for_script_approval_before_any_voice_or_render_spend(self):
        m = self.lean_run()
        self.assertEqual(m["status"], "awaiting_approval", m.get("reason"))
        self.assertEqual((FakeNarrator.stories, FakeRenderer.calls), ([], 0))
        review = os.path.join(memory.run_dir(m["run_id"]), "script.md")
        with open(review) as f:
            text = f.read()
        self.assertIn("Salt batteries are coming", text)
        self.assertIn(f"approve {m['run_id']}", text)
        self.assertEqual([r for r in memory.runs() if r["run_id"] == m["run_id"]], [])     # paused, not finished
        steps = m["lean"]["steps"]
        self.assertEqual(list(steps), ["pick", "evidence", "spine", "script"])
        self.assertTrue(all(s["runs"] == 1 for s in steps.values()))

    def test_lean_never_runs_the_in_run_lab_or_orchestrator(self):
        self.lean_run()
        self.assertNotIn("retrospective", FakeAI.calls)
        self.assertNotIn("producer_step", FakeAI.calls)
        self.assertEqual(plugins.config()["max_revisions"], 2)       # the lean overlay ends with the run

    def test_approve_resumes_without_redoing_finished_steps_and_costs_add_up(self):
        paused = self.lean_run()
        asked = len(FakeAI.calls)
        m = crew.resume(paused["run_id"], approve=True, log=lambda *_: None)
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertEqual(FakeRenderer.calls, 1)
        self.assertEqual(len(FakeNarrator.stories), 1)
        later = FakeAI.calls[asked:]
        for stage_schema in ("brief", "dossier", "treatment"):
            self.assertNotIn(stage_schema, later)                       # evidence, spine and pick were kept
        self.assertGreater(m["cost_usd"], paused["cost_usd"])
        self.assertAlmostEqual(m["cost_usd"], sum(r["est_cost_usd"] for r in ai.registry.ledger_rows(m["run_id"])), 6)
        self.assertAlmostEqual(sum(m["cost_by_stage"].values()), m["cost_usd"], 6)
        self.assertEqual(len([r for r in memory.runs() if r["run_id"] == m["run_id"]]), 1)
        self.assertEqual(economics.summary()["delivered"], 1)

    def test_reject_sends_the_script_back_and_asks_for_approval_again(self):
        paused = self.lean_run()
        m = crew.resume(paused["run_id"], reject="Open with the 40% number", log=lambda *_: None)
        self.assertEqual(m["status"], "awaiting_approval")
        board = stages.Board.load(os.path.join(memory.run_dir(m["run_id"]), "board.json"))
        self.assertEqual(board.id("script"), "script@2")
        self.assertIn("script rejected: Open with the 40% number", m["notes"])
        self.assertEqual(FakeRenderer.calls, 0)
        done = crew.resume(paused["run_id"], approve=True, log=lambda *_: None)
        self.assertEqual((done["status"], FakeRenderer.calls), ("delivered", 1))
        self.assertEqual(done["approved_script"], "script@2")           # the revised script, not the rejected one
        with self.assertRaises(ValueError):                              # nothing is waiting any more
            crew.resume(paused["run_id"], approve=True)

    def test_a_cost_overrun_stops_the_line_until_the_owner_continues(self):
        self.configure(lean={"andon_ratio": 0.01, "andon_min_usd": -1.0})
        m = self.lean_run()
        self.assertEqual(m["status"], "andon_cost", m.get("reason"))
        self.assertEqual(m["lean"]["andon"][0]["step"], "pick")
        with self.assertRaises(ValueError):
            crew.resume(m["run_id"])
        self.configure(lean={"andon_ratio": 100.0})
        m = crew.resume(m["run_id"], acknowledge=True, log=lambda *_: None)
        self.assertEqual(m["status"], "awaiting_approval", m.get("reason"))

    def test_a_held_story_with_no_beats_stops_the_line_before_any_writing(self):
        FakeAI.answers["treatment"] = {**answers()["treatment"], "beats": [],
                                       "logline": "Hold: this would be the fifth Black Friday video"}
        m = self.lean_run()
        self.assertEqual(m["status"], "no_story", m.get("reason"))
        self.assertIn("fifth Black Friday video", m["reason"])
        self.assertEqual((FakeAI.calls.count("script"), FakeAI.calls.count("review")), (0, 0))

    def test_follow_up_research_runs_only_while_a_required_viewer_question_is_unanswered(self):
        import random
        pb, _ = playbook.select("explainer", random.Random(1))
        required = [q["id"] for q in viewer_questions.for_playbook(pb) if q.get("required")]
        gap = [{"desk": "crowd_size", "task": "find the crowd estimate"}]

        def dossier(answered):
            return {**answers()["dossier"], "follow_up": gap,
                    "answers": [{"id": q, "answer": "known", "fact_ids": ["F1"]} for q in answered]}

        def rounds_for(answered):
            FakeAI.answers["dossier"] = [dossier(answered), dossier(required)]
            self.configure(lean={"approve_script": False})
            return self.lean_run()["research_rounds"]
        self.assertEqual(rounds_for(required), 0)                 # nothing a viewer must know is missing: no extra search
        self.assertEqual(rounds_for(required[:2]), 1)             # a required question is open: exactly one round

    def test_an_unsound_script_gets_exactly_one_targeted_repair_then_the_line_stops(self):
        FakeAI.answers["review"] = {**answers()["review"], "unsupported_claims": ["Sodium cells store twice the energy"]}
        m = self.lean_run()
        self.assertEqual(m["status"], "rejected_script", m.get("reason"))
        self.assertEqual((FakeAI.calls.count("script"), FakeAI.calls.count("revision"), FakeAI.calls.count("review")),
                         (1, 1, 2))                                 # draft, ONE rewrite, its re-review - no room loop
        self.assertEqual(FakeAI.calls.count("cold_viewer"), 2)
        self.assertEqual((FakeNarrator.stories, FakeRenderer.calls), ([], 0))

    def test_preflight_stops_the_line_before_any_spend_when_a_key_is_missing(self):
        fake = {"provider": "fake", "model": "f-1"}
        ai.configure({"ledger": os.path.join(self.tmp, "usage.jsonl"), "daily_budget_usd": 100,
                      "roles": {r: dict(fake) for r in ai.registry.DEFAULTS["roles"]},
                      "prices": {"fake:f-1": {"input": 1.0, "output": 10.0}},
                      "providers": {"fake": {"api_key_env": "FAKE_PREFLIGHT_KEY"}}})
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FAKE_PREFLIGHT_KEY", None)
            m = self.lean_run()
        self.assertEqual(m["status"], "preflight")
        self.assertIn("FAKE_PREFLIGHT_KEY missing", m["reason"])
        self.assertEqual((FakeAI.calls, m["cost_usd"]), ([], 0))

    def test_stop_after_splits_the_line_into_resumable_slices(self):
        """CI runs one slice per job: each pauses after its last step and the next job resumes the board."""
        self.configure(lean={"approve_script": False})
        m = crew.run(log=lambda *_: None, seed=1, mode="lean", stop_after="evidence")
        self.assertEqual(m["status"], "paused", m.get("reason"))
        self.assertEqual(list(m["lean"]["steps"]), ["pick", "evidence"])
        self.assertEqual([r for r in memory.runs() if r["run_id"] == m["run_id"]], [])     # not finished yet
        self.assertNotIn("retrospective", FakeAI.calls)
        m = crew.resume(m["run_id"], stop_after="script", log=lambda *_: None)
        self.assertEqual(m["status"], "paused", m.get("reason"))
        self.assertEqual(list(m["lean"]["steps"]), ["pick", "evidence", "spine", "script"])
        self.assertEqual((FakeNarrator.stories, FakeRenderer.calls), ([], 0))
        done = crew.resume(m["run_id"], log=lambda *_: None)
        self.assertEqual(done["status"], "delivered", done.get("reason"))
        self.assertTrue(all(s["runs"] == 1 for s in done["lean"]["steps"].values()))   # no step was redone
        self.assertEqual(len([r for r in memory.runs() if r["run_id"] == m["run_id"]]), 1)
        with self.assertRaises(ValueError):
            crew.run(log=lambda *_: None, mode="lean", stop_after="nonsense")

    def test_an_interrupted_job_saves_the_run_so_the_next_job_resumes_it(self):
        """CI sends SIGINT at its time limit: the finished steps are kept, not lost with the process."""
        self.configure(lean={"approve_script": False})
        with mock.patch.object(stages.Newsroom, "treatment", side_effect=KeyboardInterrupt):
            m = self.lean_run()
        self.assertEqual(m["status"], "interrupted", m.get("reason"))
        self.assertEqual(memory.manifest(m["run_id"])["status"], "interrupted")
        self.assertNotIn("retrospective", FakeAI.calls)
        asked = len(FakeAI.calls)
        done = crew.resume(m["run_id"], log=lambda *_: None)
        self.assertEqual(done["status"], "delivered", done.get("reason"))
        self.assertNotIn("dossier", FakeAI.calls[asked:])                       # the evidence was kept

    def test_a_failed_voice_take_resumes_at_the_voice_without_rewriting_anything(self):
        self.configure(lean={"approve_script": False})
        FakeNarrator.ok = False
        m = self.lean_run()
        self.assertEqual(m["status"], "failed_voice")
        asked = len(FakeAI.calls)
        FakeNarrator.ok = True
        done = crew.resume(m["run_id"], log=lambda *_: None)
        self.assertEqual(done["status"], "delivered", done.get("reason"))
        self.assertEqual(done["lean"]["steps"]["script"]["runs"], 1)             # the script was not redone
        self.assertEqual(done["lean"]["steps"]["voice"]["runs"], 2)
        self.assertNotIn("script", FakeAI.calls[asked:])

    def test_a_failed_render_resumes_at_the_render_keeping_voice_and_cut(self):
        self.configure(lean={"approve_script": False})
        broken = RenderResult(ok=False, video_path="", build_dir="", log="Traceback\n  File \"/x/shorts/footage.py\", line 1\nKeyError: 'in'")
        with mock.patch.object(FakeRenderer, "render", return_value=broken):
            m = self.lean_run()
        self.assertEqual(m["status"], "failed_render")
        self.assertIn("KeyError: 'in'", m["reason"])
        voices, asked = len(FakeNarrator.stories), len(FakeAI.calls)
        done = crew.resume(m["run_id"], log=lambda *_: None)
        self.assertEqual(done["status"], "delivered", done.get("reason"))
        self.assertEqual(done["lean"]["steps"]["visuals"]["runs"], 1)              # the cut was kept
        self.assertEqual(FakeNarrator.stories[voices:], [FakeNarrator.stories[0]])  # same request: the cached take
        self.assertEqual(done["rework"]["renders"], 2)
        self.assertEqual(sorted(set(FakeAI.calls[asked:]) - {"moderation", "image"}), ["publication"])   # nothing redone

    def test_approval_can_be_switched_off_for_fully_automatic_runs(self):
        self.configure(lean={"approve_script": False})
        m = self.lean_run()
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertEqual(list(m["lean"]["steps"]), [s.id for s in lean.STEPS if s.id != "approval"])


class PublishTest(StudioTestBase):
    """A delivered video is posted with a title, description, hashtags and place written for its audience."""

    def setUp(self):
        super().setUp()
        from shorts.studio import publish
        self.publish = publish

    def test_the_post_carries_the_story_the_sources_and_a_bounded_set_of_real_tags(self):
        m = self.run_crew()
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        [post] = FakePublisher.posts
        self.assertEqual(post["title"], "Salt batteries could make electric cars 40% cheaper")
        self.assertFalse(post["draft"])
        self.assertFalse(post["ai_disclosure"])                      # off by default; a platform flag, not words in the post
        text = post["description"]
        self.assertTrue(text.startswith("A carmaker will ship sodium-ion cars next year."))
        self.assertIn("Would you trade range for a cheaper electric car?", text)
        self.assertIn("Sources: example.test", text)
        tags = text.splitlines()[-1].split()
        self.assertEqual(tags, ["#News", "#Batteries", "#ElectricCars", "#Sodium", "#SignalAndStory"])   # no fyp/viral
        self.assertEqual((m["publish"]["status"], m["publish"]["url"]), ("published", "https://fb.test/reel/p1"))
        self.assertEqual(m["publish"]["platform"], "fake")
        self.assertEqual(post["duration_s"], 44.0)
        self.assertNotIn("publish", memory.runs()[-1].get("errors", []))
        self.assertGreater(m["cost_by_stage"]["publish"], 0)

    def test_numbers_the_facts_do_not_contain_never_reach_the_post(self):
        FakeAI.answers["publication"] = {**answers()["publication"], "title": "Salt batteries will save you $9,000",
                                         "lines": ["A carmaker will ship sodium-ion cars next year.",
                                                   "Buyers will save 73% on every car."]}
        self.run_crew()
        [post] = FakePublisher.posts
        self.assertEqual(post["title"], "Salt batteries are coming")           # fell back to the script's own title
        self.assertNotIn("73%", post["description"])
        self.assertNotIn("9,000", post["title"])

    def test_the_place_tag_is_resolved_to_a_configured_place_id_and_otherwise_left_out(self):
        FakeAI.answers["publication"] = {**answers()["publication"], "place": "Los Angeles"}
        self.configure(publish={"places": {"los angeles": "111222"}})
        self.run_crew()
        self.assertEqual((FakePublisher.posts[0]["place"], FakePublisher.posts[0]["place_name"]), ("111222", "Los Angeles"))
        self.assertEqual(self.publish.resolve_place("Los Angeles, California", {"Los Angeles": "1"}), "1")
        self.assertEqual(self.publish.resolve_place("Springfield", {"Los Angeles": "1"}), "")
        self.assertEqual(self.publish.resolve_place("", {"Los Angeles": "1"}), "")

    def test_a_failed_post_never_unmakes_the_video_and_can_be_retried_without_double_posting(self):
        FakePublisher.outcome = PublishResult(False, "failed", detail="HTTP 400 (code 100): permission missing")
        m = self.run_crew()
        self.assertEqual(m["status"], "delivered")
        self.assertEqual((m["publish"]["status"], "permission missing" in m["publish"]["detail"]), ("failed", True))
        self.assertTrue(any(n.startswith("publish failed") for n in m["notes"]))
        FakePublisher.outcome = None
        done = crew.publish_run(m["run_id"], log=lambda *_: None)
        self.assertEqual(done["status"], "published")
        again = crew.publish_run(m["run_id"], log=lambda *_: None)                # already posted: nothing sent
        self.assertEqual((again["status"], len(FakePublisher.posts)), ("published", 2))
        crew.publish_run(m["run_id"], force=True, log=lambda *_: None)
        self.assertEqual(len(FakePublisher.posts), 3)
        self.assertGreater(memory.manifest(m["run_id"])["cost_by_stage"]["publish"], 0)

    def test_dry_run_writes_the_post_but_sends_nothing(self):
        self.configure(publish={"enabled": False})
        m = self.run_crew()
        self.assertEqual((FakePublisher.posts, m["publish"] if "publish" in m else None), ([], None))
        self.configure(publish={"enabled": True})
        preview = crew.publish_run(m["run_id"], dry_run=True, log=lambda *_: None)
        self.assertEqual((preview["status"], FakePublisher.posts), ("dry_run", []))
        self.assertIn("#SignalAndStory", preview["description"])
        self.assertNotIn("publish", memory.manifest(m["run_id"]))

    def test_draft_mode_leaves_the_video_in_the_pages_drafts(self):
        self.configure(publish={"mode": "DRAFT"})
        m = self.run_crew()
        self.assertEqual((FakePublisher.posts[0]["draft"], m["publish"]["status"]), (True, "draft"))

    def test_nothing_is_written_when_the_platform_is_not_connected(self):
        FakePublisher.problems = ["META_PAGE_TOKEN missing (.env)"]
        calls = len(FakeAI.calls)
        m = self.run_crew()
        self.assertEqual((m["status"], m["publish"]["status"], FakePublisher.posts), ("delivered", "skipped", []))
        self.assertNotIn("publication", FakeAI.calls[calls:])               # no copywriting spend for a post that cannot go

    def test_the_lean_line_posts_after_qa_and_a_no_render_run_posts_nothing(self):
        self.configure(lean={"approve_script": False})
        m = self.run_crew(mode="lean")
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertEqual(list(m["lean"]["steps"])[-2:], ["qa", "publish"])
        self.assertEqual(len(FakePublisher.posts), 1)
        FakePublisher.posts.clear()
        planned = self.run_crew(render=False)
        self.assertEqual((planned["status"], FakePublisher.posts), ("planned", []))


class FacebookAdapterTest(StudioTestBase):
    """The Graph API calls, with the network replaced: what is sent decides where the reel is seen."""

    def setUp(self):
        super().setUp()
        from shorts.studio.adapters import facebook_reels as fb
        self.fb, self.sent = fb, []
        self.video = os.path.join(self.tmp, "v.mp4")
        with open(self.video, "wb") as f:
            f.write(b"0" * 64)
        self.env = mock.patch.dict(os.environ, {"META_PAGE_ID": "555", "META_PAGE_TOKEN": "tok"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.meta = {"title": "T", "description": "D #Tag", "place": "999", "ai_disclosure": True, "duration_s": 44.0}

    def http(self, replies):
        def fake(url, data=None, headers=None, body=None, method=None, timeout=300):
            self.sent.append({"url": url, "data": data, "headers": headers, "body": body})
            return replies.pop(0)(url) if callable(replies[0]) else replies.pop(0)
        return mock.patch.object(self.fb, "_http", fake)

    PROCESSED = {"status": {"processing_phase": {"status": "complete"},
                            "publishing_phase": {"status": "complete", "publish_status": "published"}}}

    def test_a_reel_is_started_uploaded_then_finished_with_title_description_place_and_label(self):
        replies = [{"video_id": "v1", "upload_url": "https://rupload.test/v1"}, {"success": True}, {"success": True},
                   self.PROCESSED]
        with self.http(replies):
            r = self.fb.FacebookReels().publish(self.video, self.meta)
        self.assertEqual((r.ok, r.status, r.format, r.post_id, r.url), (True, "published", "reel", "v1",
                                                                        "https://www.facebook.com/reel/v1"))
        start, upload, finish, _ = self.sent
        self.assertTrue(start["url"].endswith("/555/video_reels"))
        self.assertEqual(start["data"]["upload_phase"], "start")
        self.assertEqual((upload["url"], upload["headers"]["file_size"], upload["headers"]["Authorization"]),
                         ("https://rupload.test/v1", "64", "OAuth tok"))
        self.assertEqual({k: finish["data"][k] for k in ("upload_phase", "video_state", "title", "description", "place",
                                                         "is_ai_generated", "video_id")},
                         {"upload_phase": "finish", "video_state": "PUBLISHED", "title": "T", "description": "D #Tag",
                          "place": "999", "is_ai_generated": "true", "video_id": "v1"})

    def test_a_draft_is_left_unpublished_and_no_place_is_sent_when_there_is_none(self):
        replies = [{"video_id": "v1", "upload_url": "u"}, {"success": True}, {"success": True},
                   {"status": {"processing_phase": {"status": "complete"},
                               "publishing_phase": {"status": "complete", "publish_status": "draft"}}}]
        with self.http(replies):
            r = self.fb.FacebookReels().publish(self.video, {**self.meta, "place": "", "ai_disclosure": False}, draft=True)
        self.assertEqual(r.status, "draft")
        finish = self.sent[2]["data"]
        self.assertEqual((finish["video_state"], finish["is_ai_generated"], "place" in finish), ("DRAFT", "false", False))

    def test_a_video_over_the_reels_limit_is_posted_as_a_page_video_not_cut_or_dropped(self):
        with self.http([{"id": "vid9"}]):
            r = self.fb.FacebookReels().publish(self.video, {**self.meta, "duration_s": 118.0})
        self.assertEqual((r.ok, r.format, r.url), (True, "video", "https://www.facebook.com/555/videos/vid9"))
        self.assertTrue(self.sent[0]["url"].endswith("/555/videos"))
        self.assertIn(b'name="title"', self.sent[0]["body"])
        self.assertIn(b'name="place"', self.sent[0]["body"])
        self.assertIn("Reels limit", r.detail)

    def test_a_refusal_is_reported_not_raised_and_the_finish_is_never_retried(self):
        def refuse(url):
            raise self.fb.FacebookError("HTTP 500 (code 2): temporary")
        replies = [{"video_id": "v1", "upload_url": "u"}, {"success": True}, refuse]
        with self.http(replies), mock.patch.object(self.fb.time, "sleep"):
            r = self.fb.FacebookReels().publish(self.video, self.meta)
        self.assertEqual((r.ok, r.status), (False, "failed"))
        self.assertIn("temporary", r.detail)
        self.assertEqual(len([s for s in self.sent if s["data"] and s["data"].get("upload_phase") == "finish"]), 1)

    def test_a_processing_error_at_facebook_is_a_failed_post(self):
        replies = [{"video_id": "v1", "upload_url": "u"}, {"success": True}, {"success": True},
                   {"status": {"processing_phase": {"status": "error", "error": {"message": "Resolution too low"}}}}]
        with self.http(replies):
            r = self.fb.FacebookReels().publish(self.video, self.meta)
        self.assertEqual((r.ok, r.status), (False, "failed"))
        self.assertIn("Resolution too low", r.detail)

    def test_missing_credentials_skip_the_post_and_preflight_names_them(self):
        with mock.patch.dict(os.environ, {"META_PAGE_TOKEN": ""}):
            self.assertEqual(self.fb.FacebookReels().publish(self.video, self.meta).status, "skipped")
            self.assertIn("META_PAGE_TOKEN", self.fb.FacebookReels().preflight()["problems"][0])


class LabTest(StudioTestBase):
    """Improving the process happens in the lab, on its own budget, and learns from each failed build."""

    def setUp(self):
        super().setUp()
        from shorts.studio import lab
        self.lab = lab
        self.configure(lab={"build_budget_usd": 0.25, "max_failed_attempts": 2})

    def ask(self, name, run_id="r1"):
        evolve.record_graphic_requests(run_id, [{"name": name, "beat": 1, "purpose": f"show {name}", "inputs": "x"}])

    def test_failures_are_classified_so_the_same_one_is_recognised_next_time(self):
        c = self.lab.classify
        self.assertEqual(c("rejected by boundaries: x.py: outside allowed_paths"), "needs_shared_code_change")
        self.assertEqual(c("baseline test suite is red before any patch"), "baseline_red")
        self.assertEqual(c("the full suite failed in the scout's reuse test"), "full_suite_failure")
        self.assertEqual((c("something else"), c("")), ("unknown", "no_reason_recorded"))

    def test_the_backlog_lists_what_production_asked_for_and_no_template_draws(self):
        self.ask("Seat grid"), self.ask("Seat grid", "r2"), self.ask("Vote card"), self.ask("route_map")
        self.assertEqual([(e["name"], e["runs"]) for e in self.lab.backlog()], [("seat_grid", 2), ("vote_card", 1)])

    def test_lab_builds_under_its_own_budget_and_stops_retrying_a_template_that_keeps_failing(self):
        for name in ("alpha", "beta", "gamma"):
            self.ask(name)
        calls = []

        def builder(run_id, requests, log, tracer):
            calls.append(requests[0]["name"])
            with tracer.span("fake.build"):
                ai.registry._record("code", "fake", "f-1", "generate", ai.Usage(input_tokens=10000))   # $0.01
            return [{"name": requests[0]["name"].lower(), "status": "failed", "decision": "build_web",
                     "patch": None, "cost_usd": 0.01, "reason": "outside allowed_paths of the builder"}]
        first = self.lab.build(log=lambda *_: None, builder=builder)
        self.assertEqual([e["status"] for e in first], ["failed"] * 3)
        self.assertEqual(self.lab.history()[0]["failure"], "needs_shared_code_change")
        self.lab.build(log=lambda *_: None, builder=builder)                    # second failure each
        third = self.lab.build(log=lambda *_: None, builder=builder)
        self.assertEqual([(e["status"], "failed 2 times" in e["reason"]) for e in third], [("skipped", True)] * 3)
        self.assertEqual(len(calls), 6)
        again = self.lab.build(log=lambda *_: None, builder=builder, retry=True)
        self.assertEqual([e["status"] for e in again], ["failed"] * 3)

    def test_a_lab_budget_stops_building_the_rest_of_the_backlog(self):
        self.configure(lab={"build_budget_usd": 0.015, "max_failed_attempts": 2})
        for name in ("alpha", "beta"):
            self.ask(name)

        def builder(run_id, requests, log, tracer):
            ai.registry._record("code", "fake", "f-1", "generate", ai.Usage(input_tokens=20000))       # $0.02
            return [{"name": requests[0]["name"], "status": "applied", "decision": "build_python", "cost_usd": 0.02}]
        out = self.lab.build(log=lambda *_: None, builder=builder)
        self.assertEqual([e["status"] for e in out], ["applied", "skipped"])
        self.assertIn("lab budget", out[1]["reason"])

    def test_review_runs_the_retrospective_in_a_batch_over_runs_production_did_not_review(self):
        self.configure(lean={"approve_script": False})
        m = self.run_crew(mode="lean")
        self.assertNotIn("retrospective", FakeAI.calls)
        FakeAI.answers["retrospective"] = RETRO
        done = self.lab.review(limit=5, log=lambda *_: None)
        self.assertEqual([(d["run_id"], d["lessons"]) for d in done], [(m["run_id"], 1)])
        self.assertEqual(self.lab.review(limit=5, log=lambda *_: None), [])         # reviewed once, not again
        self.assertEqual(memory.manifest(m["run_id"])["retrospective"]["lessons"][0]["agent"], "writer")

    def test_past_builds_are_imported_with_the_engineers_own_reason_once(self):
        run = os.path.join(self.tmp, "runs", "r9")
        os.makedirs(run)
        patch = os.path.join(self.tmp, "evolution", "patches", "patch-1")
        os.makedirs(patch)
        with open(os.path.join(run, "run.json"), "w") as f:
            json.dump({"run_id": "r9", "template_builds": [{"name": "grid", "patch": "patch-1", "status": "failed",
                                                          "reason": "scout reason", "cost_usd": 0.1}]}, f)
        with open(os.path.join(patch, "patch.json"), "w") as f:
            json.dump({"root_cause": "the full suite fails in the scout test"}, f)
        self.assertEqual(len(self.lab.import_runs()), 1)
        self.assertEqual(self.lab.import_runs(), [])
        [entry] = self.lab.history()
        self.assertEqual((entry["failure"], entry["source_run"]), ("full_suite_failure", "r9"))
        self.assertIn("the full suite fails", entry["reason"])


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

    def test_the_engineer_is_told_when_a_file_it_asked_for_cannot_be_read(self):
        ask = {"summary": "s", "root_cause": "r", "risk": "low", "give_up": False, "edits": []}
        FakeAI.answers["code_patch"] = [{**ask, "need_files": ["other/secret.py"]}, {**ask, "give_up": True}]
        prompts = []
        real = FakeAI.generate
        with mock.patch.object(FakeAI, "generate", lambda s, model, prompt, **kw: prompts.append(prompt)
                               or real(s, model, prompt, **kw)):
            engineer.fix(self.proposal, log=lambda *_: None)
        [step] = json.loads(prompts[-1])["previous_attempts"]
        self.assertEqual(step["not_readable"], ["other/secret.py"])

    def test_a_red_baseline_blocks_the_engineer_before_any_model_call(self):
        engineer._write(os.path.join(self.repo, "tests/test_existing.py"),
                        "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_broken(self):\n        self.fail('already red')\n")
        rec = self.patch_with(self.FIX, self.TEST)
        self.assertEqual((rec["status"], rec["cost_usd"]), ("blocked", 0.0))
        self.assertIn("baseline test suite is red", rec["reason"])
        self.assertEqual(FakeAI.calls.count("code_patch"), 0)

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


    PB = playbook.load("explainer")
    BEATS = [{"kind": "hook", "vo": "The balloons can't fly."},
             {"kind": "text", "vo": "Gusts could hit 65 miles an hour, and the balloons are grounded above 34."},
             {"kind": "end", "vo": "Will you watch Saturday?"}]

    def graphic(self, a=65, b=34, index=1):
        items = [{"label": "Forecast gusts", "value": a, "display": f"{a} mph", "when": "", "place": "", "cue": "65"},
                 {"label": "Balloon limit", "value": b, "display": f"{b} mph", "when": "", "place": "", "cue": "34"}]
        return {"beats": [{"index": index, "kind": "graphic", "shots": [], "captions": True,
                           "graphic": {"template": "compare", "title": "Why they can't fly", "note": "",
                                       "highlight": 0, "route": False, "items": items}}]}

    def test_a_truthful_graphic_is_kept(self):
        out, notes = director.apply(copy.deepcopy(self.BEATS), self.graphic(), self.PB)
        self.assertEqual(notes, [])
        self.assertEqual(out[1]["kind"], "graphic")
        self.assertEqual([i["value"] for i in out[1]["graphic"]["items"]], [65, 34])

    def test_a_graphic_with_an_invented_number_is_dropped(self):
        out, notes = director.apply(copy.deepcopy(self.BEATS), self.graphic(b=40), self.PB)
        self.assertEqual(out[1]["kind"], "text")
        self.assertNotIn("graphic", out[1])
        self.assertIn("not in the vo or the dossier", notes[0])
        # ...unless the dossier verified it.
        out, notes = director.apply(copy.deepcopy(self.BEATS), self.graphic(b=40), self.PB, figures=["40 mph"])
        self.assertEqual(out[1]["kind"], "graphic")

    def test_the_story_decides_how_many_graphics_back_to_back_but_the_end_stays_a_card(self):
        vo = "Gusts could hit 65 miles an hour, and the balloons are grounded above 34."
        beats = [{"kind": "hook", "vo": vo}] + [{"kind": "text", "vo": vo} for _ in range(4)] + \
                [{"kind": "end", "vo": vo}]
        plan = {"beats": [self.graphic(index=i)["beats"][0] for i in range(6)]}
        out, notes = director.apply(beats, plan, self.PB)
        self.assertEqual([b["kind"] for b in out], ["graphic"] * 5 + ["end"])
        self.assertEqual(len(notes), 1)
        self.assertIn("end beat stays a card", notes[0])


    def test_a_map_may_only_show_places_named_in_the_vo_or_research(self):
        beats = [{"kind": "hook", "vo": "The parade moved."},
                 {"kind": "text", "vo": "It still starts on Central Park West and ends at Macy's."},
                 {"kind": "end", "vo": "Going?"}]
        corner = {"place": "6th Avenue and West 34th Street, New York", "label": "", "value": 0, "display": "",
                  "when": "", "cue": ""}
        start = {"place": "Central Park West and West 77th Street, New York", "label": "Start", "value": 0,
                 "display": "", "when": "", "cue": "central park west"}
        plan = {"beats": [{"index": 1, "kind": "graphic", "shots": [], "graphic": {
            "template": "map", "title": "The route", "note": "", "highlight": -1, "route": "walk",
            "items": [start, corner]}}]}
        out, notes = director.apply(copy.deepcopy(beats), plan, self.PB, research="It starts at 77th Street.")
        self.assertEqual(out[1]["kind"], "text")
        self.assertIn("'6th Avenue and West 34th Street, New York' is not named", notes[0])
        research = "It starts at 77th Street, runs down Sixth Avenue and turns onto 34th Street."
        out, notes = director.apply(copy.deepcopy(beats), plan, self.PB, research=research)
        self.assertEqual((out[1]["kind"], notes), ("graphic", []))


class GraphicRequestTest(StudioTestBase):
    def test_a_graphic_requested_in_two_runs_becomes_an_engineer_proposal(self):
        req = {"name": "Weather radar", "beat": 2, "purpose": "storm track over the city", "inputs": "storm path"}
        evolve.record_graphic_requests("run-a", [req])
        self.assertFalse(any("graphic_" in p for p in evolve.code_proposals(runs=[])))
        evolve.record_graphic_requests("run-b", [req])
        path = next(p for p in evolve.code_proposals(runs=[]) if "graphic_weather_radar" in p)
        text = open(path).read()
        self.assertIn("recurring `graphic:weather_radar`", text)
        self.assertIn("shorts/graphics/generated/", text)


class FollowUpResearchTest(StudioTestBase):
    def test_a_render_failure_tells_the_producer_the_actual_error_and_where(self):
        log = ("  3/7 Footage\nTraceback (most recent call last):\n"
               '  File "/repo/shorts/footage.py", line 175, in select\n'
               '  File "/usr/lib/python3.14/urllib/request.py", line 611, in http_error_default\n'
               "urllib.error.HTTPError: HTTP Error 403: Forbidden\n")
        self.assertEqual(stages.render_error(log), "urllib.error.HTTPError: HTTP Error 403: Forbidden "
                                                   "(at footage.py\", line 175, in select)")
        self.assertEqual(stages.render_error(""), "no log")
    def dossier(self, answered, gaps):
        return {"facts": [{"id": f"F{i + 1}", "claim": "c", "figure": ""} for i in range(answered)],
                "answers": [{"id": q, "answer": "a", "fact_ids": ["F1"]} for q in ["what", "where"][:answered]],
                "follow_up": [{"desk": "crowd_size", "task": "find the crowd estimate"}] if gaps else []}

    def run_follow_up(self, dossiers):
        from unittest import mock
        searched = []

        def search(tracer, brief, headlines, region, asked, desks, cfg, notebook=None):
            searched.append(sorted(desks))
            return {"answer": "more", "desks": [{"desk": d, "answer": "x", "sources": []} for d in desks],
                    "sources": [{"title": "t", "url": "https://u"}], "searches": ["q"], "failed_desks": []}, notebook
        research = {"answer": "a", "desks": [], "sources": [], "searches": [], "dossier": dossiers.pop(0)}
        with mock.patch.object(stages, "research_desks", search), \
                mock.patch.object(stages.FactDesk, "run", lambda *a, **k: dossiers.pop(0)):
            with telemetry.Tracer(self.tmp, "t", []) as tracer:
                out, rounds = stages.follow_up(tracer, research, {}, [], "US", [], plugins.config(), lambda *_: None)
        return out, rounds, searched

    def test_the_fact_desk_gaps_are_researched_until_closed(self):
        out, rounds, searched = self.run_follow_up([self.dossier(1, True), self.dossier(2, False)])
        self.assertEqual((rounds, searched), (1, [["follow_up_1_crowd_size"]]))
        self.assertEqual(len(out["desks"]), 1)
        self.assertEqual(out["dossier"]["follow_up"], [])

    def test_a_round_that_adds_nothing_stops_the_loop(self):
        out, rounds, _ = self.run_follow_up([self.dossier(1, True), self.dossier(1, True), self.dossier(2, False)])
        self.assertEqual(rounds, 1)


class ResearcherAgentTest(StudioTestBase):
    BRIEF = {"topic": "sodium batteries", "angle": "cheaper storage", "audience_value": "power bills"}
    URL = "https://example.test/battery"

    def setUp(self):
        super().setUp()
        plugins.register("runtime", "scripted", ScriptedRuntime)
        self.configure(adapters={"trends": "fake", "renderer": "fake", "probe": "fake", "runtime": "scripted",
                                 "metrics": "jsonl", "narrator": "fake"})
        ScriptedRuntime.scripts, ScriptedRuntime.specs = {}, []

    def researcher(self, tools, prompt):
        hits = tools["web_search"].invoke({"query": "sodium battery cost", "topic": "news", "time_range": "any"})
        url = hits["results"][0]["url"]
        pages = tools["read_pages"].invoke({"urls": [url, "https://invented.test/x"], "focus": "cost"})["pages"]
        page, refused = pages
        self.assertIn("error", refused)
        return {"summary": "Cheaper cells.", "unknown": ["2027 price"],
                "findings": [{"claim": page["text"], "figure": "30%", "source_url": url, "date": "2026"},
                             {"claim": "Invented", "figure": "", "source_url": "https://invented.test/x", "date": ""}]}

    def test_a_researcher_searches_reads_and_may_only_cite_pages_its_tools_returned(self):
        from shorts.studio.team import researcher
        ScriptedRuntime.scripts["Researcher"] = self.researcher
        with telemetry.Tracer(self.tmp, "t", []) as tracer:
            out = researcher.investigate(tracer, self.BRIEF, [], "US", desks={"numbers": "find the cost"})
        note = out["desks"][0]
        self.assertEqual([f["source_url"] for f in note["findings"]], [self.URL])
        self.assertEqual(note["dropped_uncited"], 1)
        self.assertIn("Not found: 2027 price", note["answer"])
        self.assertEqual((out["sources"], out["searches"], out["pages_read"]),
                         ([{"title": "Battery research", "url": self.URL}], ["sodium battery cost"], [self.URL]))
        self.assertEqual(ScriptedRuntime.specs[0].max_turns, plugins.config()["researcher"]["max_turns"])

    def test_the_researcher_sees_its_search_budget_and_is_stopped_at_it(self):
        from shorts.studio.team import researcher
        tools = {t.name: t for t in researcher.research_tools(researcher.Notebook(), budget=2)}
        ask = lambda q: tools["web_search"].invoke({"query": q, "topic": "general", "time_range": None})
        self.assertEqual([ask("a").get("searches_left"), ask("b").get("searches_left")], [1, 0])
        self.assertIn("searches are used", ask("c")["error"])

    def test_a_question_any_desk_already_asked_is_answered_free_from_the_notebook(self):
        from shorts.studio.team import researcher
        ai.configure({**ai.registry._config(), "search_cache": os.path.join(self.tmp, "cache")})
        notebook = researcher.Notebook()
        one = {t.name: t for t in researcher.research_tools(notebook, budget=3)}      # two desks, one notebook
        two = {t.name: t for t in researcher.research_tools(notebook, budget=3)}
        ask = lambda tools, q: tools["web_search"].invoke({"query": q, "topic": "general", "time_range": None})  # noqa: E731
        first = ask(one, "Sodium battery cost")
        again = ask(two, "cost of battery, sodium")                                   # same words, other order
        self.assertEqual(first["results"], again["results"])
        self.assertIn("already searched", again["note"])
        self.assertNotIn("searches_left", again)
        self.assertEqual(len(ai.registry.ledger_rows()), 1)                          # one paid search, not two
        self.assertEqual(first["searches_left"], 2)

    def test_a_page_read_once_is_not_paid_for_again(self):
        ai.configure({**ai.registry._config(), "search_cache": os.path.join(self.tmp, "cache"),
                      "roles": {**ai.registry._config()["roles"], "search": {"provider": "fake", "model": "f-1",
                                                                              "cache_hours": 12}}})
        reads = []
        real = FakeAI.extract
        FakeAI.extract = lambda self, model, urls, **kw: (reads.append(list(urls)), real(self, model, urls, **kw))[1]
        try:
            role = ai.web_search(role="search")
            first = role.extract(["https://a.test/1", "https://a.test/2"])
            second = role.extract(["https://a.test/2", "https://a.test/3"])
        finally:
            FakeAI.extract = real
        self.assertEqual(reads, [["https://a.test/1", "https://a.test/2"], ["https://a.test/3"]])
        self.assertEqual([p.url for p in second.pages], ["https://a.test/2", "https://a.test/3"])
        self.assertEqual(len(first.pages), 2)

    def test_search_falls_back_to_the_next_engine_and_stops_retrying_a_dead_one(self):
        from shorts.studio.team import researcher

        class Down(ai.Provider):
            name, calls = "down", 0

            def search(self, model, query, **kw):
                Down.calls += 1
                raise ai.AIError("TAVILY_API_KEY missing (.env)")
        ai.register_provider("down", Down)
        ai.configure({**ai.registry._config(), "roles": {**ai.registry._config()["roles"],
                                                          "search": {"provider": "down", "model": "advanced"}}})
        tools = {t.name: t for t in researcher.research_tools(researcher.Notebook())}
        first = tools["web_search"].invoke({"query": "a", "topic": "general", "time_range": None})
        tools["web_search"].invoke({"query": "b", "topic": "general", "time_range": None})
        self.assertEqual((first["engine"], Down.calls), ("search_hosted", 1))

    def test_the_fact_desk_sends_a_researcher_after_a_gap_and_keeps_its_sources(self):
        from shorts.studio.team import researcher
        from shorts.studio.team.fact_desk import FactDesk

        def fact_desk(tools, prompt):
            back = tools["ask_researcher"].invoke({"desk": "crowd size", "task": "find the crowd estimate"})
            return {"facts": [{"claim": "Cells cost less", "figure": "30%", "comparison": "", "kind": "number",
                               "source": "Battery research", "url": back["sources"][0]["url"], "date": "2026",
                               "confidence": "reported"}],
                    "answers": [], "connections": [], "surprise": "", "human_stake": "", "viewer_relevance": "",
                    "open_questions": [], "visual_world": [], "follow_up": []}
        ScriptedRuntime.scripts.update({"Researcher": self.researcher, "Fact desk": fact_desk})
        research = {"query": "ctx", "answer": "", "desks": [], "sources": [], "searches": []}
        with telemetry.Tracer(self.tmp, "t", []) as tracer:
            desk = FactDesk()
            dossier = desk.run(tracer, self.BRIEF, research, notebook=researcher.Notebook())
        self.assertEqual(dossier["facts"][0]["url"], self.URL)             # survives the source check
        self.assertEqual([d["desk"] for d in research["desks"]], ["fact_desk_crowd_size"])
        self.assertEqual(ScriptedRuntime.specs[0].max_turns, plugins.config()["researcher"]["fact_desk_max_turns"])


class TavilyProviderTest(unittest.TestCase):
    def test_depth_country_topic_and_credits(self):
        from shorts.ai.tavily import TavilyProvider
        sent = []
        p = TavilyProvider({})
        p._post = lambda path, body: sent.append(body) or (
            {"results": [{"url": f"https://u/{i}", "raw_content": "t"} for i in range(6)]} if path == "/extract"
            else {"results": [{"url": "https://u", "title": "T", "content": "passage", "published_date": "d"}]})
        general = p.search("advanced", "q", country="US", topic="general")
        news = p.search("basic", "q", country="US", topic="news")
        pages = p.extract("advanced", [f"https://u/{i}" for i in range(6)])
        self.assertEqual((sent[0]["country"], general.usage.credits, general.sources[0].snippet),
                         ("united states", 2, "passage"))
        self.assertNotIn("country", sent[1])
        self.assertEqual((news.usage.credits, sent[1]["include_published_date"]), (1, True))
        self.assertEqual(pages.usage.credits, 2)                           # 1 credit per 5 pages read


class InRunGraphicsBuilderTest(StudioTestBase):
    def test_a_missing_template_is_built_and_loaded_during_the_run(self):
        from shorts.studio import graphics_builder
        calls = []

        def fix(path, log, overrides):
            calls.append((os.path.basename(path), overrides))
            return {"id": "patch-1", "status": "validated", "cost_usd": 0.2}

        reqs = [{"name": "Weather radar", "beat": 2, "purpose": "storm track", "inputs": "path"},
                {"name": "compare", "beat": 3, "purpose": "already drawn", "inputs": ""}]
        out = graphics_builder.build("run-a", reqs, log=lambda *_: None, fix=fix,
                                     apply=lambda pid, log, overrides: {"status": "applied"},
                                     reload=lambda: ["weather_radar"])
        self.assertEqual(calls, [("graphic_weather_radar.md", graphics_builder.BOUNDS)])
        self.assertEqual([(b["status"], b["templates"]) for b in out], [("applied", ["weather_radar"])])

    def test_a_failed_build_loads_nothing(self):
        from shorts.studio import graphics_builder
        out = graphics_builder.build("run-a", [{"name": "floor plan"}], log=lambda *_: None,
                                     fix=lambda *a, **k: {"id": "p", "status": "failed", "reason": "red test passed"},
                                     apply=lambda *a, **k: self.fail("must not apply"),
                                     reload=lambda: self.fail("must not reload"))
        self.assertEqual((out[0]["status"], out[0]["templates"]), ("failed", []))

    def test_the_in_run_engineer_may_only_add_new_template_files(self):
        from shorts.studio import graphics_builder
        cfg = engineer.settings(graphics_builder.BOUNDS)
        test = {"kind": "test", "path": "tests/test_evolved_radar.py", "find": "", "replace": "x = 1\n"}
        edit = {"kind": "fix", "path": "shorts/graphics/generated/compare.py", "find": "class Compare",
                "replace": "class Compare2"}
        with self.assertRaisesRegex(engineer.PatchError, "may only add new files"):
            engineer.build_patch([edit, test], cfg)
        outside = {"kind": "fix", "path": "shorts/compose.py", "find": "", "replace": "x = 1\n"}
        with self.assertRaisesRegex(engineer.PatchError, "outside allowed_paths"):
            engineer.build_patch([outside, test], cfg)
        new = {"kind": "fix", "path": "shorts/graphics/generated/radar_new.py", "find": "", "replace": "x = 1\n"}
        self.assertIn("shorts/graphics/generated/radar_new.py", engineer.build_patch([new, test], cfg)["files"])

    def test_a_template_file_added_mid_run_is_loaded_by_reload(self):
        from shorts.graphics import generated
        extra = tempfile.mkdtemp()
        with open(os.path.join(extra, "zz_probe.py"), "w") as f:
            f.write("from . import register, Template\n\n@register\nclass Probe(Template):\n    name = 'zz_probe'\n")
        generated.__path__.append(extra)
        try:
            self.assertEqual(generated.reload(), ["zz_probe"])
            self.assertIn("zz_probe", director.plan_schema()["properties"]["beats"]["items"]["properties"]
                          ["graphic"]["properties"]["template"]["enum"])
        finally:
            generated.__path__.remove(extra)
            generated.TEMPLATES.pop("zz_probe", None)
            import sys
            sys.modules.pop("shorts.graphics.generated.zz_probe", None)
            shutil.rmtree(extra)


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


class ProducerRuntime(RegistryRuntime):
    """The executive producer is played from a script that calls its real tools; every other member
    runs through the registry runtime (FakeAI), as in the scripted crew tests."""
    name = "producer"
    sessions, prompts = [], []

    def run(self, spec, prompt):
        if spec.name != "Executive producer":
            return super().run(spec, prompt)
        ProducerRuntime.prompts.append(prompt)
        tools = {t.name: t for t in spec.tools}
        steps = []

        def call(tool, **args):
            out = tools[tool].invoke({"why": f"test: {tool}", **args})
            steps.append((tool, out))
            return out
        script = ProducerRuntime.sessions.pop(0)
        return AgentResult(data=script(call, steps))


DELIVER = {"verdict": "deliver", "reason": "clear and sourced", "what_made_it_work": "", "what_to_do_differently": ""}


def produce_up_to_script(call):
    call("commission")
    call("research", desks=[])
    call("fact_check")
    call("write_treatment", notes=[])
    call("write_script", notes=[])


def finish_production(call):
    call("plan_sound", notes=[])
    call("record_voice")
    call("direct_visuals", notes=[])
    call("render_video")
    return DELIVER


class AutonomousNewsroomTest(StudioTestBase):
    def setUp(self):
        super().setUp()
        plugins.register("runtime", "producer", ProducerRuntime)
        self.configure(adapters={"trends": "fake", "renderer": "fake", "probe": "fake", "runtime": "producer",
                                 "metrics": "jsonl", "narrator": "fake"})
        ProducerRuntime.sessions, ProducerRuntime.prompts = [], []

    def produce(self, *sessions):
        ProducerRuntime.sessions = list(sessions)
        return self.run_crew(mode="autonomous")

    def test_the_producer_runs_the_newsroom_and_hard_rules_hold_whatever_it_decides(self):
        def session(call, steps):
            produce_up_to_script(call)
            early = call("record_voice")                      # untested script: refused, with what to do
            call("test_script")
            again = call("test_script")                       # nothing changed since: no progress
            missing = call("read_artifact", id="cut")
            script = call("read_artifact", id="script@1")
            out = finish_production(call)
            self.assertEqual((early["ok"], early["status"]), (False, "untested_script"))
            self.assertIn("test_script", early["problem"])
            self.assertIn("no progress", again["error"])
            self.assertEqual(missing["status"], "unknown_artifact")
            self.assertIn("draft", script["content"])
            self.assertTrue(all(o["ok"] for n, o in steps[-4:]), steps[-4:])
            self.assertIn("run_cost_usd", steps[-1][1])
            return out

        m = self.produce(session)
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertEqual(m["orchestration"], "autonomous")
        self.assertTrue(os.path.exists(m["video"]) and os.path.exists(m["thumbnail"]))
        self.assertEqual((m["producer"]["verdict"], m["producer"]["sessions"]), ("deliver", 1))
        run_dir = memory.run_dir(m["run_id"])
        with open(os.path.join(run_dir, "decisions.md")) as f:
            decisions = f.read()
        self.assertIn("`record_voice` **(refused/failed)**", decisions)
        self.assertIn("Verdict: deliver", decisions)
        with open(os.path.join(run_dir, "report.md")) as f:
            self.assertIn("| record_voice | test: record_voice | test_script on the current script first", f.read())
        board = plugins.read_json(os.path.join(run_dir, "board.json"))
        self.assertEqual(board["items"]["media_qa"][-1]["made_from"], {"render": "render@1"})
        self.assertEqual(len(board["log"]), m["producer"]["tool_calls"])
        self.assertTrue(any(s["name"] == "tool.render_video" for s in telemetry.load_trace(run_dir)))

    def test_the_producer_sends_a_lost_script_back_and_nothing_is_built_on_stale_work(self):
        good = FakeAI.answers["cold_viewer"]
        FakeAI.answers["cold_viewer"] = {**good, "understood": False, "confusion": "Who is Maya and what happened?"}

        def session(call, steps):
            produce_up_to_script(call)
            lost = call("test_script")
            FakeAI.answers["cold_viewer"] = good
            call("revise_script", notes=["Open with who you are and what happened, then why now"])
            passed = call("test_script")
            call("plan_sound", notes=[])
            call("record_voice")
            call("revise_script", notes=["Say the price in dollars"])   # a late rewrite outdates the voice
            call("test_script")
            stale = call("direct_visuals", notes=[])
            self.assertFalse(lost["passed"])
            self.assertIn("script.cold_viewer", " ".join(lost["failed_gates"]))
            self.assertTrue(passed["passed"])
            self.assertEqual(stale["status"], "stale_input")
            self.assertIn("redo", stale["problem"])
            return finish_production(call)

        m = self.produce(session)
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertEqual(sum(1 for a in m["writing_attempts"] if a.get("quality_repair")), 2)
        self.assertEqual(len(FakeNarrator.stories), 2)                 # re-recorded after the rewrite

    def test_a_refused_finish_resumes_the_producer_from_the_board(self):
        def early_finish(call, steps):
            produce_up_to_script(call)
            call("test_script")
            return DELIVER

        def resumed(call, steps):
            return finish_production(call)

        m = self.produce(early_finish, resumed)
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertEqual(m["producer"]["sessions"], 2)
        self.assertIn("Your finish was refused: no render has passed media QA", ProducerRuntime.prompts[1])
        self.assertIn("script@1", ProducerRuntime.prompts[1])

    def test_a_killed_story_or_a_failed_render_is_never_delivered(self):
        FakeProbe.report = MediaReport(**{**vars(GOOD_MEDIA), "has_audio": False, "silent_ratio": 1.0,
                                          "audio_mean_db": -120})

        def session(call, steps):
            produce_up_to_script(call)
            call("test_script")
            finish_production(call)
            self.assertEqual(steps[-1][1]["status"], "failed_qa")
            return {**DELIVER, "verdict": "kill", "reason": "the audio is silent"}

        m = self.produce(session)
        self.assertEqual(m["status"], "killed")
        self.assertEqual(m["video"], os.path.join(memory.run_dir(m["run_id"]), "rejected.mp4"))
        self.assertNotIn("thumbnail", m)

    def test_producer_notes_survive_a_re_cut_with_the_scouts_advice(self):
        from shorts.studio import graphics_builder
        FakeAI.answers["edit_plan"] = {**FakeAI.answers["edit_plan"], "graphic_requests": [
            {"name": "seat grid", "beat": 2, "purpose": "more seats, same share", "inputs": "counts"}]}
        built = [{"name": "seat grid", "decision": "reuse", "status": "reused", "templates": [], "cost_usd": 0.0,
                  "advice": "for 'seat grid' use the existing template compare"}]

        def session(call, steps):
            produce_up_to_script(call)
            call("test_script")
            call("plan_sound", notes=[])
            call("record_voice")
            cut = call("direct_visuals", notes=["Show both seat counts"])
            self.assertTrue(cut["ok"], cut)
            call("render_video")
            return DELIVER

        with mock.patch.object(graphics_builder, "build", return_value=built):
            m = self.produce(session)
        self.assertEqual(m["status"], "delivered", m.get("reason"))

RETRO = {"summary": "The opening never said where the battery plant is.",
         "lessons": [{"agent": "writer", "lesson": "Name the place and the date in the first line the host speaks.",
                      "evidence": "cold viewer asked where it happened", "scope": "archetype"}],
         "blame": [{"agent": "writer", "failure": "opening skipped the where", "severity": "major"}]}


class TeamLearningTest(StudioTestBase):
    def test_a_runs_lesson_reaches_the_blamed_agent_in_the_next_run(self):
        FakeAI.answers["retrospective"] = RETRO
        first = self.run_crew()
        self.assertEqual(first["retrospective"]["blame"][0]["agent"], "writer")
        self.assertNotIn("Name the place", FakeAI.systems["script"])
        second = self.run_crew()
        self.assertIn("Name the place and the date", FakeAI.systems["script"])
        self.assertNotIn("Name the place", FakeAI.systems["brief"])         # only the agent it was written for
        record = memory.runs()[-1]
        self.assertEqual(record["run_id"], second["run_id"])
        self.assertEqual(len(record["lessons_shown"]["writer"]), 1)
        self.assertEqual(record["blame"][0]["severity"], "major")
        self.assertEqual(record["agent_versions"]["writer"], {"version": 1, "slot": "champion"})

    def test_a_lesson_that_lowers_fitness_is_retired(self):
        from shorts.studio import lessons
        [x] = lessons.add(RETRO["lessons"], "r0", "explainer", "sodium batteries")
        runs = [{"run_id": f"s{i}", "archetype": "explainer", "status": "delivered", "critic_weighted": 5.0,
                 "lessons_shown": {"writer": [x["id"]]}} for i in range(3)]
        runs += [{"run_id": f"b{i}", "archetype": "explainer", "status": "delivered", "critic_weighted": 9.0}
                 for i in range(3)]
        out = lessons.judge(runs, {}, log=lambda *_: None)
        self.assertEqual(out[x["id"]]["status"], "retired")
        self.assertEqual(lessons.active("writer"), [])

    def test_a_lesson_against_a_house_rule_can_be_retired_and_the_retrospective_sees_the_rules(self):
        from shorts.studio import lessons
        from shorts.studio.team import retrospective
        [x] = lessons.add(RETRO["lessons"], "r0", "explainer", "sodium batteries")
        lessons.retire(x["id"], "contradicts host_sign_on")
        self.assertEqual(lessons.active("writer"), [])
        self.assertEqual(lessons.state()[x["id"]]["reason"], "contradicts host_sign_on")
        host = {"name": "Maya Chen", "channel": "Signal & Story",
                "sign_on": {"placement": "after_hook", "line": "I'm Maya Chen, for Signal and Story."}}
        ev = json.loads(retrospective.evidence({"host": host, "brief": {}}))
        self.assertIn("Never open the video with it", ev["house_rules"][0])

    def test_a_craft_challenger_is_screened_on_frozen_cases_before_real_runs(self):
        from shorts.studio import craft, eval_set, team_evolution
        m = self.run_crew()
        self.assertEqual(m["eval_case"], m["run_id"])                     # frozen automatically
        craft.propose("writer", ["Open on the place and the day, then the number that matters."], "lost openings")
        real = eval_set.run_eval("writer", log=lambda *_: None)            # replays write + judges with FakeAI
        self.assertEqual((real["cases"], real["regression"]), (1, False), real["rows"])
        self.assertEqual(real["rows"][0]["challenger"]["critic"], real["rows"][0]["champion"]["critic"])
        self.assertIn("Open on the place", FakeAI.systems["script"])        # the challenger arm used its craft

        def worse(tracer, case, key, version):
            return {"score": 0.9 if version == 1 else 0.4}
        eval_set.run_eval("writer", replay_fn=worse, log=lambda *_: None)
        d = team_evolution.judge_craft("writer", memory.runs())
        self.assertEqual(d["decision"], "retired")
        self.assertIsNone(craft.status()["writer"]["challenger"])


class CapabilityTest(StudioTestBase):
    def meta(self, **over):
        today = datetime.date.today().isoformat()
        return {"info": {"name": "chartkit", "version": "1.2.0", "license": "MIT", "summary": "charts",
                         "classifiers": [], **over}, "urls": [{"upload_time_iso_8601": today, "size": 10_000}]}

    def test_copyleft_or_stale_packages_are_rejected_before_anything_is_installed(self):
        from shorts.studio import adopt
        ran = []
        run = lambda cmd, **_: ran.append(cmd) or (0, "")
        old = self.meta(license="GPL-3.0")
        old["urls"][0]["upload_time_iso_8601"] = "2019-01-01"
        e = adopt.adopt("pypi", "chartkit", get=lambda url: old, run=run, log=lambda *_: None)
        self.assertEqual(e["status"], "rejected")
        self.assertTrue(any("allowlist" in p for p in e["problems"]) and any("days old" in p for p in e["problems"]))
        self.assertEqual(ran, [])

    def test_a_vetted_package_is_sandbox_tested_pinned_and_can_be_rolled_back(self):
        from shorts.studio import adopt
        req = os.path.join(self.tmp, "requirements-evolved.txt")
        self.configure(adoption={**plugins.DEFAULTS["adoption"], "requirements": req})
        ran = []
        run = lambda cmd, **_: ran.append(cmd) or (0, "")
        e = adopt.adopt("pypi", "chartkit", why="bar races", get=lambda url: self.meta(), run=run, log=lambda *_: None)
        self.assertEqual(e["status"], "adopted")
        self.assertIn("--target", ran[-3 if "pip-audit" not in ran[0][0] else -3])   # sandbox install first
        self.assertTrue(any("import chartkit" in c[-1] for c in ran))
        with open(req) as f:
            self.assertIn("chartkit==1.2.0", f.read())
        adopt.rollback("pypi", "chartkit", run=run)
        self.assertEqual(adopt.adopted(), {})
        with open(req) as f:
            self.assertNotIn("chartkit", f.read())

    def test_the_scout_checks_what_exists_and_its_reuse_advice_skips_the_build(self):
        from shorts.studio import capability, graphics_builder
        asked = []

        def ask(prompt):
            asked.append(json.loads(prompt))
            return {"decision": "reuse", "target": "route_map", "reason": "route_map already animates a path",
                    "brief": "list the turns as waypoints", "lookups": []}
        registry = lambda cmd, **_: subprocess.CompletedProcess(cmd, 0, json.dumps(
            {"results": [{"name": "flight-path", "type": "block", "title": "Flight path", "description": "arc"}]}), "")
        scout = lambda tracer, name, need, log: capability.scout(tracer, name, need, log=log, ask=ask, run=registry)
        fixes = []
        with mock.patch.object(capability.web_render, "BIN", sys.executable):   # sandboxes have no node_modules
            out = graphics_builder.build("run-a", [{"name": "parade path", "purpose": "the route between places"}],
                                         log=lambda *_: None, scout=scout, fix=lambda *a, **k: fixes.append(a))
        self.assertEqual((out[0]["status"], fixes), ("reused", []))
        self.assertIn("route_map", out[0]["advice"])
        self.assertIn("route_map", [c["name"] for c in asked[0]["reuse"]])
        self.assertEqual(asked[0]["registry"][0]["name"], "flight-path")
        with open(os.path.join(self.tmp, "evolution", "decisions", "parade_path.md")) as f:
            self.assertIn("**Decision:** reuse `route_map`", f.read())

    def test_web_template_builds_may_add_html_only_inside_their_own_folder(self):
        from shorts.studio import graphics_builder
        web = engineer.settings(graphics_builder.bounds("build_web", "bar_race"))
        self.assertEqual(engineer.check_path("shorts/graphics/web/templates/bar_race/index.html", web, "fix"),
                         "shorts/graphics/web/templates/bar_race/index.html")
        for path, cfg in (("shorts/graphics/web/templates/route_map/index.html", web),
                          ("shorts/graphics/generated/bar_race.html", engineer.settings(graphics_builder.BOUNDS))):
            with self.assertRaises(engineer.PatchError):
                engineer.check_path(path, cfg, "fix")

    def test_a_toolkit_module_must_meet_the_strict_tool_contract(self):
        from shorts.studio import toolkit
        loose = types.SimpleNamespace(TOOL={"name": "fx_rate", "description": "Exchange rate between currencies",
                                            "parameters": {"type": "object", "properties": {"base": {}},
                                                           "required": []}}, run=lambda a: {})
        self.assertIn("strict", toolkit.contract_problems(loose))
        loose.TOOL["parameters"].update(required=["base"], additionalProperties=False)
        self.assertEqual(toolkit.contract_problems(loose), "")

    def test_a_requested_tool_is_scouted_first_and_a_build_that_registers_nothing_is_reverted(self):
        from shorts.studio import capability, tool_builder

        def scout_says(decision, target=""):
            def scout(tracer, name, need, kind, log):
                self.assertEqual(kind, "tool")
                out = {"decision": decision, "target": target, "reason": "checked", "brief": "fetch the forecast"}
                return {**out, "path": capability.write_decision(name, need, kind, out, {})}
            return scout

        built, reverted = [], []
        fix = lambda path, **k: built.append((path, k["overrides"])) or {"id": "p1", "status": "validated"}
        common = dict(log=lambda *_: None, fix=fix, apply=lambda pid, **_: {"status": "applied"},
                      reload=lambda: [], revert=lambda pid, **k: reverted.append(pid))
        out = tool_builder.build(None, "r1", "Wind Forecast", "wind speed by hour", "city, date",
                                 scout=scout_says("decline"), **common)
        self.assertEqual((out["status"], built), ("declined", []))
        out = tool_builder.build(None, "r1", "Wind Forecast", "wind speed by hour", "city, date",
                                 scout=scout_says("build_python"), **common)
        self.assertEqual((out["status"], reverted), ("rolled_back", ["p1"]))
        path, bounds = built[0]
        self.assertEqual(bounds["allowed_paths"], ["shorts/studio/toolkit/"])
        with open(path) as f:
            self.assertIn("shorts/studio/toolkit/wind_forecast.py", f.read())


class SpecialistRuntime(ProducerRuntime):
    """Also plays data-defined specialists: they search with their real tool, then cite what they found."""

    def run(self, spec, prompt):
        if spec.name != "Weather desk":
            return super().run(spec, prompt)
        tools = {t.name: t for t in spec.tools}
        found = tools["web_search"].invoke({"query": "storm wind forecast", "topic": "news", "time_range": "day"})
        url = found["results"][0]["url"]
        return AgentResult(data={"findings": [{"claim": "Gusts may reach 50 mph", "figure": "50 mph",
                                               "source_url": url, "date": "Nov 26"},
                                              {"claim": "Invented", "figure": "", "source_url": "https://x.test",
                                               "date": ""}],
                                 "unknown": [], "summary": "Wind forecast for the route."})


class EvolvingTeamTest(AutonomousNewsroomTest):
    def setUp(self):
        super().setUp()
        plugins.register("runtime", "producer", SpecialistRuntime)

    def test_the_producer_adds_a_specialist_and_its_findings_reach_the_dossier(self):
        def session(call, steps):
            call("commission")
            call("research", desks=[])
            call("fact_check")
            made = call("propose_specialist", name="Weather desk", purpose="Finds official wind and storm forecasts.",
                        instructions="Search the national weather service and city emergency management for the "
                                     "forecast on the day; report wind speeds with their source and time.", tools=[])
            out = call("consult_specialist", name="weather_desk", task="Wind forecast on parade morning")
            again = call("fact_check")                                   # new research: not "no progress"
            self.assertTrue(made["ok"] and out["ok"] and again["ok"], (made, out, again))
            self.assertEqual((out["findings"], out["dropped_uncited"]), (1, 1))
            call("write_treatment", notes=[])
            call("write_script", notes=[])
            call("test_script")
            return finish_production(call)

        m = self.produce(session)
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertEqual(memory.runs()[-1]["specialists"], ["weather_desk"])
        self.assertIn("specialist: weather_desk", [d["desk"] for d in m["research"]["desks"]])
        from shorts.studio import specialists
        self.assertEqual(specialists.load("weather_desk")["status"], "trial")      # on the roster for the next run


class PagesTest(StudioTestBase):
    """One pipeline, several channels: a page changes who presents, what is scouted, and where it is posted."""

    SPORT = {"name": "Pitch Report", "region": "gb", "beat": "Premier League football", "queries": ["Premier League"],
             "archetypes": ["sport"], "hashtag": "PitchReport",
             "host": {"name": "Sam Ortiz", "role": "Football", "voice_persona": "energetic", "character": "a fan"},
             "publish": {"mode": "DRAFT"}}

    def setUp(self):
        super().setUp()
        self.configure(pages_dir=os.path.join(self.tmp, "pages"))

    @staticmethod
    def sign_on_as(name, channel):
        FakeAI.answers["brief"]["archetype"] = "sport"
        for draft in (FakeAI.answers["script"] if isinstance(FakeAI.answers["script"], list) else [FakeAI.answers["script"]]):
            for beat in draft["beats"]:
                beat["vo"] = beat["vo"].replace("Maya Chen, for Signal and Story", f"{name}, for {channel}")

    def test_a_page_is_validated_and_normalised_and_credentials_are_never_stored(self):
        from shorts.studio import pages
        page = pages.save("pitch-report", self.SPORT, create=True)
        self.assertEqual((page["region"], page["publish"]["token_env"], page["include_trends"]),
                         ("GB", "META_PAGE_TOKEN_PITCH_REPORT", False))
        self.assertEqual([p["slug"] for p in pages.all_pages()], ["pitch-report"])
        for bad in ({**self.SPORT, "archetypes": ["nope"]}, {**self.SPORT, "token": "x"}, {"name": ""},
                    {**self.SPORT, "host": {"name": "A", "voice_persona": "robot"}}):
            with self.assertRaises(pages.PageError):
                pages.validate("p", bad)
        with self.assertRaises(pages.PageError):
            pages.save("pitch-report", self.SPORT, create=True)
        with self.assertRaises(pages.PageError):
            pages.save("../etc", self.SPORT)

    def test_a_run_for_a_page_uses_its_channel_host_beat_archetypes_and_credentials(self):
        from shorts.studio import pages
        pages.save("pitch-report", self.SPORT)
        self.sign_on_as("Sam Ortiz", "Pitch Report")
        seen = []
        with mock.patch.object(FakeTrends, "coverage", lambda s, topic, region: seen.append((topic, region)) or HEADLINES), \
             mock.patch.object(FakeTrends, "fetch", side_effect=AssertionError("trends are off for this page")):
            m = self.run_crew(page="pitch-report")
        self.assertEqual(m["status"], "delivered", m.get("reason"))
        self.assertEqual(seen[0], ("Premier League", "GB"))
        self.assertEqual((m["page"], m["region"]), ("pitch-report", "GB"))
        self.assertEqual((m["host"]["name"], m["host"]["channel"], m["host"]["voice_id"]),
                         ("Sam Ortiz", "Pitch Report", "v-energy"))
        self.assertIn("I'm Sam Ortiz, for Pitch Report.", " ".join(b.get("vo", "") for b in m["script"]["beats"]))
        self.assertIn("Premier League football", FakeAI.systems["brief"])
        self.assertEqual(FakePublisher.posts[0]["draft"], True)
        self.assertIn("#PitchReport", FakePublisher.posts[0]["description"])
        self.assertEqual(memory.runs()[-1]["page"], "pitch-report")
        self.assertIsNone(plugins.config()["page"])                              # the overlay ended with the run

    def test_a_page_cannot_post_with_another_pages_credentials(self):
        from shorts.studio import pages
        from shorts.studio.adapters import facebook_reels
        pages.save("pitch-report", self.SPORT)
        self.configure(pages_dir=os.path.join(self.tmp, "pages"), adapters={"publisher": "facebook_reels"})
        with mock.patch.dict(os.environ, {"META_PAGE_ID": "1", "META_PAGE_TOKEN": "t"}), pages.activate("pitch-report"):
            check = facebook_reels.FacebookReels().preflight()
        self.assertIn("META_PAGE_ID_PITCH_REPORT", check["problems"][0])

    def test_pages_do_not_block_each_others_topics_and_a_beat_with_nothing_to_cover_skips(self):
        from shorts.studio import pages
        pages.save("pitch-report", self.SPORT)
        pages.save("daily", {"name": "Daily"})
        self.sign_on_as("Sam Ortiz", "Pitch Report")
        self.assertEqual(self.run_crew(page="pitch-report")["status"], "delivered")
        self.assertEqual(memory.recent_topics(page="daily"), [])
        self.assertEqual(memory.recent_topics(page="pitch-report"), ["sodium batteries"])
        FakeAI.answers["brief"] = {**FakeAI.answers["brief"], "skip": True, "suitability": 2}
        self.assertEqual(self.run_crew(page="pitch-report")["status"], "no_suitable_topic")




class StrictSchemaTest(unittest.TestCase):
    """OpenAI strict structured output rejects an object unless every property is required (optional = nullable)."""

    def test_every_crew_members_output_schema_is_strict(self):
        import importlib
        import inspect
        import pkgutil
        from shorts.studio import team
        from shorts.studio.team import Member
        bad = []

        def walk(s, path):
            if isinstance(s, dict):
                if "properties" in s:
                    loose = set(s["properties"]) ^ set(s.get("required", []))
                    if loose or s.get("additionalProperties") is not False:
                        bad.append((path, sorted(loose)))
                for k, v in s.items():
                    walk(v, f"{path}.{k}")
            elif isinstance(s, list):
                for v in s:
                    walk(v, path)
        for m in pkgutil.iter_modules(team.__path__):
            mod = importlib.import_module(f"shorts.studio.team.{m.name}")
            for name, cls in inspect.getmembers(mod, inspect.isclass):
                if issubclass(cls, Member) and cls.__module__ == mod.__name__ and "notebook" not in \
                        inspect.signature(cls).parameters:
                    walk(cls().schema(), name)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
