"""Audience feedback loop: real viewer analytics -> performance, leaks, fitness, lessons, agent tools."""
import datetime
import json
import os
import types
import unittest

from shorts.studio import leaks, performance
from shorts.studio.ports import AgentResult, AgentRuntime, InsightsSource

from tests.test_studio import StudioTestBase

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
DURATION = 88.967                       # the real GTA reel (runs/20261130-191008-cf35)
FPS = 30
TIMELINE = [{"kind": k, "start": s, "frames": f} for k, s, f in (
    ("hook", 0, 212), ("headline", 212, 205), ("text", 417, 262), ("headline", 679, 110), ("graphic", 789, 218),
    ("text", 1007, 174), ("text", 1181, 213), ("text", 1394, 345), ("text", 1739, 183), ("text", 1922, 302),
    ("text", 2224, 141), ("end", 2365, 304))]


def reel_payload():
    with open(os.path.join(FIXTURES, "reel_insights.json")) as f:
        return json.load(f)


class PerformanceTest(unittest.TestCase):
    def test_the_graph_payload_is_normalised_to_plain_numbers(self):
        p = performance.normalise(reel_payload(), DURATION)
        self.assertEqual((p["plays"], p["total_plays"], p["replays"]), (62, 76, 14))
        self.assertAlmostEqual(p["avg_watch_s"], 30.45, places=2)
        self.assertAlmostEqual(p["avg_view_pct"], 34.2, places=1)
        self.assertEqual((p["reactions"], p["comments"], p["shares"], p["follows"]), (0, 0, 0, 0))
        self.assertEqual(len(p["retention"]), 41)

    def test_renamed_metrics_are_still_read(self):
        payload = {"data": [{"name": "post_video_views", "values": [{"value": 300}]},
                            {"name": "total_video_avg_time_watched", "values": [{"value": 15000}]},
                            {"name": "post_video_social_actions", "values": [{"value": {"SHARE": 4, "COMMENT": 2}}]},
                            {"name": "post_video_likes_by_reaction_type", "values": [{"value": {"LIKE": 5, "LOVE": 1}}]}]}
        p = performance.normalise(payload, 60)
        self.assertEqual((p["plays"], p["avg_view_pct"], p["shares"], p["comments"], p["reactions"]), (300, 25.0, 4, 2, 6))
        self.assertIsNone(p["hook_hold"])

    def test_hook_hold_reads_the_calibrated_axis_not_the_index(self):
        # Read as one point per second, 3 s would be 0.77; the curve actually spans the whole reel.
        p = performance.normalise(reel_payload(), DURATION)
        self.assertGreater(p["hook_hold"], 0.95)
        self.assertEqual(p["retention_basis"], "full_span")

    def test_watch_score_blends_average_watch_and_hook_hold(self):
        self.assertAlmostEqual(performance.watch_score({"avg_view_pct": 40, "hook_hold": 0.8}), 0.7 * 40 + 0.3 * 80)
        self.assertEqual(performance.watch_score({"avg_view_pct": 40, "hook_hold": None}), 40)

    def test_a_young_page_baseline_is_shrunk_toward_the_studio(self):
        self.assertEqual(performance.baseline([50] * 10, [30] * 10), 50)
        self.assertAlmostEqual(performance.baseline([50], [30] * 10), (1 * 50 + 4 * 30) / 5)
        self.assertEqual(performance.baseline([], [30, 30]), 30)
        self.assertIsNone(performance.baseline([], []))

    def test_lift_is_relative_to_the_baseline(self):
        self.assertAlmostEqual(performance.lift(55, 50), 0.1)
        self.assertIsNone(performance.lift(55, None))

    def test_only_mature_posts_count(self):
        posted = datetime.datetime(2026, 11, 30, 19, 41)
        now = posted + datetime.timedelta(hours=80)
        self.assertTrue(performance.mature({"plays": 150}, posted, now))
        self.assertFalse(performance.mature({"plays": 62}, posted, now))
        self.assertFalse(performance.mature({"plays": 500}, posted, posted + datetime.timedelta(hours=30)))


class LeaksTest(unittest.TestCase):
    def test_calibration_picks_the_axis_whose_area_matches_the_average_watch(self):
        p = performance.normalise(reel_payload(), DURATION)
        ax = leaks.axis(p["retention"], DURATION, p["avg_watch_s"])
        self.assertEqual(ax["basis"], "full_span")
        self.assertAlmostEqual(ax["step"], DURATION / 40, places=3)
        self.assertLess(ax["error"], 0.1)

    def test_calibration_recognises_a_per_second_curve(self):
        points = [1 - 0.02 * i for i in range(41)]            # 1.0 -> 0.2 over 40 s, then a flat tail
        implied = sum((points[i] + points[i + 1]) / 2 for i in range(40)) + points[-1] * (120 - 40)
        self.assertEqual(leaks.axis(points, 120, implied)["basis"], "per_second")

    def test_without_an_average_the_axis_is_flagged_as_assumed(self):
        ax = leaks.axis([1, 0.5, 0.2], 30, None)
        self.assertEqual((ax["basis"], ax["error"]), ("full_span", None))

    def test_retention_is_mapped_onto_beats_and_the_biggest_drop_ranks_first(self):
        p = performance.normalise(reel_payload(), DURATION)
        story = [{"vo": f"line {i}"} for i in range(len(TIMELINE))]
        rows = leaks.attribute(p["retention"], leaks.axis(p["retention"], DURATION, p["avg_watch_s"])["step"],
                               leaks.beats(TIMELINE, story, FPS))
        self.assertEqual(len(rows), 12)
        self.assertAlmostEqual(rows[0]["enter"], 1.0)
        for a, b in zip(rows, rows[1:]):
            self.assertAlmostEqual(a["exit"], b["enter"], places=6)
        top = leaks.top(rows, 2)
        self.assertEqual([r["i"] for r in top], [2, 0])
        self.assertEqual(top[0]["vo"], "line 2")
        self.assertGreater(top[0]["lost"], 0.2)

    def test_beats_past_the_curve_hold_the_last_value(self):
        rows = leaks.attribute([1.0, 0.5], 1.0, [{"i": 0, "kind": "hook", "start": 0, "end": 1, "vo": ""},
                                                 {"i": 1, "kind": "end", "start": 1, "end": 5, "vo": ""}])
        self.assertEqual((rows[1]["enter"], rows[1]["exit"], rows[1]["lost"]), (0.5, 0.5, 0.0))


POSTED = datetime.datetime(2026, 11, 30, 19, 41, 21)


def payload(plays, avg_ms, retention=None):
    data = [{"name": "blue_reels_play_count", "values": [{"value": plays}]},
            {"name": "post_video_avg_time_watched", "values": [{"value": avg_ms}]}]
    if retention:
        data.append({"name": "post_video_retention_graph",
                     "values": [{"value": {str(i): v for i, v in enumerate(retention)}}]})
    return {"data": data}


class FakeInsights(InsightsSource):
    """The insights port with the network replaced: {post_id: payload}; records what it was asked."""
    replies, asked = {}, []

    def __init__(self, options=None):
        pass

    def fetch(self, post_id):
        FakeInsights.asked.append(post_id)
        reply = FakeInsights.replies[post_id]
        if isinstance(reply, Exception):
            raise reply
        return reply


class LearningBase(StudioTestBase):
    def setUp(self):
        from shorts.studio import plugins
        plugins.register("insights", "fake", FakeInsights)
        FakeInsights.replies, FakeInsights.asked = {}, []
        super().setUp()

    def configure(self, **over):
        adapters = {"trends": "fake", "renderer": "fake", "probe": "fake", "runtime": "registry",
                    "metrics": "jsonl", "narrator": "fake", "publisher": "fake", "insights": "fake"}
        super().configure(**{"adapters": adapters, "pages_dir": os.path.join(self.tmp, "pages"),
                             "env_file": os.path.join(self.tmp, ".env"), **over})

    def published(self, run_id, post_id, page=None, posted=POSTED, duration=60.0, archetype="explainer",
                  topic=None, beats=None):
        """A delivered, posted run as crew.py leaves it: run.json, story.json, timeline and the memory line."""
        from shorts.studio import memory
        d = memory.run_dir(run_id)
        os.makedirs(os.path.join(d, "build"), exist_ok=True)
        beats = beats or [{"kind": "hook", "vo": f"{run_id} opens"}, {"kind": "text", "vo": "middle"},
                          {"kind": "end", "vo": "close"}]
        third = int(duration * FPS / 3)
        with open(os.path.join(d, "run.json"), "w") as f:
            json.dump({"run_id": run_id, "page": page, "status": "delivered", "media": {"duration_s": duration},
                       "brief": {"topic": topic or f"topic {run_id}", "archetype": archetype},
                       "script": {"title": f"Title {run_id}", "beats": beats},
                       "publish": {"status": "published", "post_id": post_id, "at": posted.isoformat(),
                                   "title": f"Title {run_id}", "hashtags": ["Tag"], "platform": "facebook_reels"}}, f)
        with open(os.path.join(d, "story.json"), "w") as f:
            json.dump({"beats": beats}, f)
        with open(os.path.join(d, "build", "timeline.json"), "w") as f:
            json.dump([{"kind": b["kind"], "start": i * third, "frames": third} for i, b in enumerate(beats)], f)
        memory.append({"run_id": run_id, "at": posted.isoformat(), "status": "delivered", "page": page,
                       "topic": topic or f"topic {run_id}", "archetype": archetype, "host": "Maya Chen",
                       "critic_weighted": 8.0, "duration_s": duration, "cost_usd": 0.5, "lessons_shown": {}})


class FitnessTest(unittest.TestCase):
    RUN = {"run_id": "r1", "status": "delivered", "critic_weighted": 8.0}

    def fit(self, m):
        from shorts.studio import evolve
        return evolve.run_fitness(self.RUN, {"r1": m})

    def test_without_audience_numbers_fitness_is_the_critic(self):
        self.assertEqual(self.fit({}), 8.0)

    def test_a_hand_recorded_average_keeps_the_old_blend(self):
        self.assertAlmostEqual(self.fit({"avg_view_pct": 40}), 0.7 * 4 + 0.3 * 8)

    def test_an_immature_post_carries_no_audience_weight(self):
        self.assertEqual(self.fit({"views": 59, "avg_view_pct": 30.8}), 8.0)
        self.assertEqual(self.fit({"views": 500, "avg_view_pct": 30.8, "mature": False}), 8.0)

    def test_a_mature_post_is_judged_on_its_lift_and_the_critic_fades_with_evidence(self):
        at_floor = self.fit({"views": 100, "avg_view_pct": 60, "audience_score": 7.5, "mature": True})
        self.assertAlmostEqual(at_floor, 0.7 * 7.5 + 0.3 * 8)
        big = self.fit({"views": 5000, "avg_view_pct": 60, "audience_score": 7.5, "mature": True})
        self.assertAlmostEqual(big, 0.9 * 7.5 + 0.1 * 8)


class InsightsAdapterTest(StudioTestBase):
    def setUp(self):
        super().setUp()
        from unittest import mock
        from shorts.studio.adapters import facebook_reels as fb
        self.fb, self.sent = fb, []
        env = mock.patch.dict(os.environ, {"META_PAGE_ID": "555", "META_PAGE_TOKEN": "tok-secret"})
        env.start()
        self.addCleanup(env.stop)

    def http(self, reply):
        from unittest import mock

        def fake(url, data=None, headers=None, body=None, method=None, timeout=300):
            self.sent.append({"url": url, "data": data, "method": method})
            return reply
        return mock.patch.object(self.fb, "_http", fake)

    def test_insights_are_read_with_a_get_and_only_allowlisted_metrics_come_back(self):
        reply = reel_payload()
        reply["data"].append({"name": "post_video_ad_break_earnings", "values": [{"value": 99}]})
        with self.http(reply):
            out = self.fb.FacebookInsights().fetch("1170183632034138")
        self.assertEqual(len(self.sent), 1)
        self.assertIn("/1170183632034138/video_insights?", self.sent[0]["url"])
        self.assertIsNone(self.sent[0]["data"])
        names = {row["name"] for row in out["data"]}
        self.assertIn("blue_reels_play_count", names)
        self.assertNotIn("post_video_ad_break_earnings", names)
        self.assertNotIn("tok-secret", json.dumps(out))

    def test_a_post_id_that_is_not_a_number_is_refused_before_any_call(self):
        with self.http({}):
            for bad in ("1/../me/accounts", "me", "", "12?fields=access_token"):
                with self.assertRaises(self.fb.FacebookError):
                    self.fb.FacebookInsights().fetch(bad)
        self.assertEqual(self.sent, [])

    def test_without_credentials_nothing_is_called(self):
        from unittest import mock
        with mock.patch.dict(os.environ, {"META_PAGE_TOKEN": ""}), self.http({}):
            with self.assertRaises(self.fb.FacebookError):
                self.fb.FacebookInsights().fetch("123")
        self.assertEqual(self.sent, [])


class InsightsSyncTest(LearningBase):
    def test_the_snapshot_due_is_the_latest_label_reached_and_not_yet_taken(self):
        from shorts.studio import insights
        h = lambda n: POSTED + datetime.timedelta(hours=n)
        self.assertIsNone(insights.due(POSTED, set(), h(10)))
        self.assertEqual(insights.due(POSTED, set(), h(30)), "24h")
        self.assertIsNone(insights.due(POSTED, {"24h"}, h(30)))
        self.assertEqual(insights.due(POSTED, {"24h"}, h(80)), "72h")
        self.assertEqual(insights.due(POSTED, set(), h(200)), "7d")
        self.assertIsNone(insights.due(POSTED, {"7d"}, h(400)))

    def test_sync_snapshots_each_post_once_per_label_and_is_idempotent(self):
        from shorts.studio import insights, plugins
        self.published("r1", "111")
        FakeInsights.replies = {"111": payload(40, 12000, [1, 0.6, 0.3])}
        now = POSTED + datetime.timedelta(hours=30)
        out = insights.sync(now=now, log=lambda *_: None)
        self.assertEqual(out["snapshots"], 1)
        snap = insights.latest("r1")
        self.assertEqual((snap["label"], snap["metrics"]["plays"], snap["mature"]), ("24h", 40, False))
        self.assertEqual(insights.sync(now=now, log=lambda *_: None)["snapshots"], 0)
        self.assertEqual(FakeInsights.asked, ["111"])
        self.assertEqual(plugins.get("metrics").all(), {}, "an immature post never reaches the metrics store")

    def test_a_mature_post_is_written_to_the_metrics_store_with_its_lift(self):
        from shorts.studio import insights, plugins
        self.published("r1", "111", posted=POSTED - datetime.timedelta(days=10))
        self.published("r2", "222")
        FakeInsights.replies = {"111": payload(500, 24000), "222": payload(300, 36000)}
        insights.sync(now=POSTED + datetime.timedelta(hours=80), log=lambda *_: None)
        m = plugins.get("metrics").all()
        self.assertEqual((m["r1"]["avg_view_pct"], m["r1"]["mature"], m["r1"]["lift"]), (40.0, True, None))
        self.assertEqual((m["r2"]["avg_view_pct"], m["r2"]["views"], m["r2"]["source"]), (60.0, 300, "insights"))
        self.assertAlmostEqual(m["r2"]["lift"], 0.5)
        self.assertAlmostEqual(m["r2"]["audience_score"], 7.5)

    def test_one_failing_post_does_not_stop_the_others(self):
        from shorts.studio import insights
        from shorts.studio.adapters.facebook_reels import FacebookError
        self.published("r1", "111")
        self.published("r2", "222")
        FakeInsights.replies = {"111": FacebookError("HTTP 400"), "222": payload(40, 12000)}
        out = insights.sync(now=POSTED + datetime.timedelta(hours=30), log=lambda *_: None)
        self.assertEqual(out["snapshots"], 1)
        self.assertEqual([e["run_id"] for e in out["errors"]], ["r1"])

    def test_each_page_reads_with_its_own_credentials(self):
        from unittest import mock
        from shorts.studio import insights, pages, plugins
        pages.save("sports", {"name": "Sports Desk", "beat": "sport"}, create=True)
        self.published("r1", "111", page="sports")
        seen = []

        def fetch(_, post_id):
            seen.append(plugins.config()["publish"]["token_env"])
            return payload(40, 12000)
        with mock.patch.object(FakeInsights, "fetch", fetch):
            insights.sync(now=POSTED + datetime.timedelta(hours=30), log=lambda *_: None)
        self.assertEqual(seen, [pages.env_names("sports")[1]])

    def test_the_dashboard_loop_reads_insights_at_most_once_per_interval(self):
        from unittest import mock
        from shorts.studio import console, insights
        t0 = POSTED
        with mock.patch.object(insights, "sync", return_value={"snapshots": 0, "errors": []}) as s:
            console.INSIGHTS["last"] = None
            for minutes in (0, 10, 20):
                console.insights_tick(t0 + datetime.timedelta(minutes=minutes))
            self.assertEqual(s.call_count, 2)
            self.configure(insights={"sync": False})
            console.INSIGHTS["last"] = None
            console.insights_tick(t0)
            self.assertEqual(s.call_count, 2)

    def test_a_live_refresh_is_rate_limited_per_post(self):
        from shorts.studio import insights
        self.published("r1", "111")
        FakeInsights.replies = {"111": payload(40, 12000)}
        now = POSTED + datetime.timedelta(hours=5)
        self.assertFalse(insights.refresh("r1", now)["cached"])
        self.assertTrue(insights.refresh("r1", now + datetime.timedelta(minutes=30))["cached"])
        self.assertFalse(insights.refresh("r1", now + datetime.timedelta(minutes=61))["cached"])
        self.assertEqual(FakeInsights.asked, ["111", "111"])
        with self.assertRaises(KeyError):
            insights.refresh("not-posted", now)


class ToolRuntime(AgentRuntime):
    """A runtime that can call tools: plays a script {agent title: fn(tools, prompt) -> data}."""
    name = "tools"
    scripts, specs = {}, []

    def can_use_tools(self, role):
        return True

    def run(self, spec, prompt):
        ToolRuntime.specs.append(spec)
        return AgentResult(data=ToolRuntime.scripts[spec.name]({t.name: t for t in spec.tools}, prompt))


class AudienceData(LearningBase):
    """Three posts on the sports page (two mature) and one on the default page, all read once."""

    def seed(self):
        from shorts.studio import insights, pages
        pages.save("sports", {"name": "Sports Desk", "beat": "sport"}, create=True)
        old = POSTED - datetime.timedelta(days=10)
        self.published("s1", "101", page="sports", posted=old, topic="cup final penalties",
                       beats=[{"kind": "hook", "vo": "Nobody saw the penalty coming."}, {"kind": "text", "vo": "b"},
                              {"kind": "end", "vo": "c"}])
        self.published("s2", "102", page="sports", posted=old + datetime.timedelta(days=1), topic="transfer window",
                       beats=[{"kind": "hook", "vo": "Today, the transfer window."}, {"kind": "text", "vo": "b"},
                              {"kind": "end", "vo": "c"}])
        self.published("s3", "103", page="sports", posted=POSTED, topic="cup final tickets")
        self.published("d1", "201", posted=old, topic="gta refund")
        FakeInsights.replies = {"101": payload(400, 30000, [1, 0.9, 0.7, 0.6]),
                                "102": payload(300, 12000, [1, 0.5, 0.3, 0.2]),
                                "103": payload(20, 15000, [1, 0.8, 0.5, 0.4]),
                                "201": payload(900, 20000, [1, 0.7, 0.4, 0.3])}
        insights.sync(now=POSTED + datetime.timedelta(hours=30), log=lambda *_: None)

    def call(self, name, **args):
        from shorts.studio import pages, toolkit
        with pages.activate(args.pop("_page", "sports")):
            return toolkit.call(name, args)


class AudienceToolsTest(AudienceData):
    def setUp(self):
        super().setUp()
        self.seed()

    def test_page_performance_lists_only_this_pages_posts_with_lift(self):
        out = self.call("page_performance", page="", limit=10)
        self.assertEqual([p["run_id"] for p in out["posts"]], ["s3", "s2", "s1"])
        self.assertEqual(out["summary"]["mature"], 2)
        s2 = next(p for p in out["posts"] if p["run_id"] == "s2")
        self.assertTrue(s2["mature"])
        self.assertLess(s2["lift"], 0)  # s2 held viewers worse than s1, the page's only earlier post
        self.assertFalse(next(p for p in out["posts"] if p["run_id"] == "s3")["mature"])

    def test_top_leaks_names_the_beat_and_what_was_said(self):
        out = self.call("top_leaks", run_id="s2")
        self.assertEqual(out["leaks"][0]["beat"], 0)
        self.assertEqual(out["leaks"][0]["narration"], "Today, the transfer window.")
        self.assertIn("error", self.call("top_leaks", run_id="nope"))

    def test_best_hooks_ranks_this_pages_openings_by_hook_hold(self):
        out = self.call("best_hooks", page="", archetype="")
        self.assertEqual(out["best"][0]["hook"], "Nobody saw the penalty coming.")
        self.assertIn("Today, the transfer window.", [h["hook"] for h in out["best"] + out["worst"]])
        self.assertTrue(out["note"])

    def test_search_past_runs_finds_this_pages_coverage_with_its_numbers(self):
        out = self.call("search_past_runs", query="cup final", page="")
        self.assertEqual({m["run_id"] for m in out["matches"]}, {"s1", "s3"})
        self.assertEqual(self.call("search_past_runs", query="gta refund", page="")["matches"], [])

    def test_compare_and_copy_tools(self):
        out = self.call("compare_posts", run_ids=["s1", "s2", "zz"])
        self.assertEqual([p["run_id"] for p in out["posts"]], ["s1", "s2", "zz"])
        self.assertIn("error", out["posts"][2])
        self.assertEqual(self.call("past_post_copy", page="")["posts"][0]["title"], "Title s3")

    def test_refresh_insights_reports_cached_reads_and_hides_platform_errors(self):
        from unittest import mock
        from shorts.studio import insights
        now = POSTED + datetime.timedelta(hours=30, minutes=10)
        with mock.patch.object(insights.datetime, "datetime", wraps=datetime.datetime) as clock:
            clock.now.return_value = now
            out = self.call("refresh_insights", run_id="s1")
        self.assertTrue(out["cached"])
        self.assertEqual(FakeInsights.asked.count("101"), 1)
        self.assertIn("not a published post", self.call("refresh_insights", run_id="zz")["error"])

    def test_no_tool_result_ever_contains_a_credential(self):
        from unittest import mock
        secret = "EAAG-super-secret-token"
        with mock.patch.dict(os.environ, {"META_PAGE_TOKEN": secret, "META_PAGE_TOKEN_SPORTS": secret}):
            outs = [self.call("page_performance", page="", limit=5), self.call("top_leaks", run_id="s1"),
                    self.call("compare_posts", run_ids=["s1", "s2"]), self.call("refresh_insights", run_id="s3"),
                    self.call("search_past_runs", query="cup", page=""), self.call("best_hooks", page="", archetype=""),
                    self.call("past_post_copy", page=""), self.call("search_lessons", agent="", query="")]
        self.assertNotIn(secret, json.dumps(outs))


class ToolWiringTest(AudienceData):
    def setUp(self):
        super().setUp()
        from shorts.studio import plugins
        plugins.register("runtime", "tools", ToolRuntime)
        ToolRuntime.scripts, ToolRuntime.specs = {}, []

    def use_tool_runtime(self, **over):
        from shorts.studio import plugins
        self.configure(adapters={**plugins.config()["adapters"], "runtime": "tools"}, **over)

    def ask_showrunner(self):
        from shorts import telemetry
        from shorts.studio.team.showrunner import Showrunner
        with telemetry.Tracer(self.tmp, "t", []) as tracer:
            return Showrunner().ask(tracer, "{}")

    def test_a_tool_less_runtime_gets_no_configured_tools(self):
        from shorts.studio import plugins
        from shorts.studio.team import configured_tools
        self.assertEqual(configured_tools("showrunner", "editorial", plugins.get("runtime")), [])

    def test_each_agent_gets_its_configured_tools_with_room_to_call_them(self):
        self.use_tool_runtime()
        ToolRuntime.scripts["Showrunner"] = lambda tools, _: {"seen": sorted(tools)}
        self.assertEqual(self.ask_showrunner(), {"seen": ["page_performance", "search_past_runs"]})
        self.assertGreaterEqual(ToolRuntime.specs[-1].max_turns, 6)

    def test_tool_calls_are_capped_per_turn(self):
        self.use_tool_runtime(agent_tools={"calls_per_turn": 2})

        def script(tools, _):
            return {"r": [tools["search_past_runs"].invoke({"query": "cup", "page": ""}) for _ in range(3)]}
        ToolRuntime.scripts["Showrunner"] = script
        r = self.ask_showrunner()["r"]
        self.assertIn("matches", r[1])
        self.assertIn("budget", r[2]["error"])

    def test_lean_runs_and_the_switch_turn_tools_off(self):
        from shorts.studio import lean, plugins
        from shorts.studio.team import configured_tools
        self.use_tool_runtime()
        with plugins.overlay(lean.overrides()):
            self.assertEqual(configured_tools("showrunner", "editorial", plugins.get("runtime")), [])
        self.use_tool_runtime(agent_tools={"enabled": False})
        self.assertEqual(configured_tools("showrunner", "editorial", plugins.get("runtime")), [])


class AnalystTest(AudienceData):
    REVIEW = {"summary": "The opening named the topic instead of the stake.",
              "diagnosis": [{"beat": 0, "agent": "writer", "why": "'Today, the transfer window' states a topic"}],
              "lessons": [{"agent": "writer", "lesson": "Open on the consequence for the fan, not the topic name.",
                           "evidence": "s2 lost 50% in the first beat vs 10% for s1", "scope": "page"}],
              "audience_brief": "Sports viewers stay for a surprise in the first line and leave on topic labels."}

    def setUp(self):
        super().setUp()
        from shorts.studio import plugins
        plugins.register("runtime", "tools", ToolRuntime)
        self.configure(adapters={**plugins.config()["adapters"], "runtime": "tools"})
        ToolRuntime.scripts, ToolRuntime.specs = {}, []
        self.seed()

    def review(self, run_id="s2", script=None):
        from shorts import telemetry
        from shorts.studio import audience
        ToolRuntime.scripts["Audience analyst"] = script or (lambda tools, prompt: self.REVIEW)
        with telemetry.Tracer(self.tmp, "t", []) as tracer:
            return audience.review(run_id, tracer)

    def test_the_analyst_reads_code_built_evidence_and_its_lessons_are_scoped_to_the_page(self):
        from shorts.studio import lessons
        seen = {}

        def script(tools, prompt):
            seen["evidence"], seen["tools"] = json.loads(prompt), sorted(tools)
            return self.REVIEW
        out = self.review(script=script)
        self.assertEqual(seen["evidence"]["post"]["run_id"], "s2")
        self.assertEqual(seen["evidence"]["leaks"]["leaks"][0]["narration"], "Today, the transfer window.")
        self.assertIn("refresh_insights", seen["tools"])
        self.assertEqual(out["lessons"][0]["scope"], "page")
        stored = lessons.active("writer")
        self.assertEqual((stored[0]["page"], stored[0]["source"]), ("sports", "analyst"))

    def test_a_post_is_reviewed_once_and_an_immature_one_not_at_all(self):
        calls = []
        self.review(script=lambda t, p: (calls.append(1), self.REVIEW)[1])
        self.review(script=lambda t, p: (calls.append(1), self.REVIEW)[1])
        self.assertEqual(len(calls), 1)
        with self.assertRaises(ValueError):
            self.review("s3")

    def test_the_brief_reaches_the_writer_of_that_page_only(self):
        from shorts.studio import audience, pages
        self.review()
        with pages.activate("sports"):
            self.assertIn("surprise in the first line", audience.brief_section())
        self.assertNotIn("surprise", audience.brief_section())

    def test_page_lessons_are_shown_only_on_their_page(self):
        from shorts.studio import craft, lessons, pages
        self.review()
        ctx = types.SimpleNamespace(archetype="other", topic="x", topic_vector=None)
        with pages.activate("sports"):
            self.assertEqual(len(lessons.relevant("writer", ctx)), 1)
        self.assertEqual(lessons.relevant("writer", ctx), [])

    def test_live_reads_inside_one_review_are_budgeted(self):
        from unittest import mock
        self.configure(adapters={**__import__("shorts.studio.plugins", fromlist=["x"]).config()["adapters"]},
                       insights={"live_per_review": 1, "live_per_hour": 1000})
        reads = []

        def script(tools, _):
            reads.extend(tools["refresh_insights"].invoke({"run_id": rid}) for rid in ("s1", "s2"))
            return self.REVIEW
        with mock.patch("shorts.studio.insights.datetime") as dt:
            dt.datetime.now.return_value = POSTED + datetime.timedelta(hours=40)
            dt.datetime.fromisoformat = datetime.datetime.fromisoformat
            self.review(script=script)
        self.assertEqual([r["cached"] for r in reads], [False, True])
        self.assertIn("budget", reads[1]["note"])

    def test_the_console_tick_reviews_posts_the_moment_they_mature(self):
        from shorts.studio import audience, console
        ToolRuntime.scripts["Audience analyst"] = lambda tools, prompt: self.REVIEW
        FakeInsights.replies["103"] = payload(250, 15000, [1, 0.8, 0.5, 0.4])
        console.INSIGHTS["last"] = None
        out = console.insights_tick(POSTED + datetime.timedelta(hours=80))
        self.assertEqual(out["matured"], ["s3"])
        self.assertEqual(out["reviews"], 1)
        self.assertIn("s3", audience.reviewed())
        self.configure(insights={"review": False})
        self.assertEqual(audience.review_matured(["s1"]), [])


if __name__ == "__main__":
    unittest.main()
