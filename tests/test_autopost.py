"""The unattended poster a scheduled job (GitHub Actions) calls: paces reels through the day within budget."""
import datetime
import unittest
from unittest import mock

from tests.test_learning import LearningBase

DAY = datetime.datetime(2026, 12, 1)


class PaceTest(unittest.TestCase):
    def due(self, hour, today=0, last24=None, per_day=6):
        from shorts.studio import autopost
        return autopost.due(DAY + datetime.timedelta(hours=hour), per_day, today, today if last24 is None else last24)

    def test_reels_are_spread_evenly_through_the_day(self):
        self.assertTrue(self.due(0.1)[0])
        self.assertFalse(self.due(3.9, today=1)[0])
        self.assertTrue(self.due(4.1, today=1)[0])
        self.assertTrue(self.due(23.5, today=5)[0])
        self.assertFalse(self.due(23.9, today=6)[0])

    def test_a_late_day_catches_up_one_reel_per_tick(self):
        self.assertTrue(self.due(20, today=1)[0])

    def test_facebook_caps_thirty_api_reels_in_any_24_hours(self):
        ok, reason = self.due(12, today=10, last24=30, per_day=60)
        self.assertFalse(ok)
        self.assertIn("30", reason)


class AutopostTest(LearningBase):
    def setUp(self):
        super().setUp()
        self.configure()
        self.ran = []

    def fake_run(self, **kw):
        self.ran.append(kw)
        return {"run_id": "new", "status": "delivered", "publish": {"status": "published"}, "cost_usd": 0.6}

    def tick(self, now, spent=0.0, budget=10.0, **kw):
        from shorts.studio import autopost
        with mock.patch("shorts.studio.crew.run", self.fake_run), \
                mock.patch("shorts.ai.registry.spent_today", return_value=spent), \
                mock.patch("shorts.ai.registry._config", return_value={"daily_budget_usd": budget}):
            return autopost.tick(now=now, per_day=kw.pop("per_day", 6), log=lambda *_: None, **kw)

    def test_a_due_tick_makes_and_posts_one_reel_for_the_page(self):
        out = self.tick(DAY + datetime.timedelta(hours=1), page="sports")
        self.assertEqual(out["action"], "ran")
        self.assertEqual(out["status"], "delivered")
        self.assertEqual(self.ran, [{"page": "sports"}])

    def test_it_waits_when_todays_quota_so_far_is_posted(self):
        self.published("a", "1", posted=DAY + datetime.timedelta(hours=0, minutes=20))
        out = self.tick(DAY + datetime.timedelta(hours=2))
        self.assertEqual(out["action"], "idle")
        self.assertEqual(self.ran, [])

    def test_only_the_pages_own_posts_count(self):
        self.published("a", "1", page="other", posted=DAY + datetime.timedelta(minutes=20))
        self.assertEqual(self.tick(DAY + datetime.timedelta(hours=2), page="sports")["action"], "ran")

    def test_it_stops_before_the_daily_budget_runs_out(self):
        out = self.tick(DAY + datetime.timedelta(hours=1), spent=9.3, budget=10.0)
        self.assertEqual(out["action"], "idle")
        self.assertIn("budget", out["reason"])
        self.assertEqual(self.ran, [])

    def test_learning_runs_every_tick_even_when_no_reel_is_due(self):
        from shorts.studio import insights
        self.published("a", "1", posted=DAY + datetime.timedelta(minutes=20))
        with mock.patch.object(insights, "sync", return_value={"snapshots": 1, "errors": [], "matured": []}) as s:
            out = self.tick(DAY + datetime.timedelta(hours=2))
        s.assert_called_once()
        self.assertEqual(out["insights"]["snapshots"], 1)

    def unfinished(self, run_id, status, orchestration="lean", resumes=0, page=None):
        import json
        import os
        from shorts.studio import memory
        os.makedirs(memory.run_dir(run_id), exist_ok=True)
        with open(os.path.join(memory.run_dir(run_id), "run.json"), "w") as f:
            json.dump({"run_id": run_id, "page": page, "status": status, "orchestration": orchestration,
                       "resumes": resumes}, f)

    def tick_resuming(self, now):
        resumed = []

        def resume(run_id, **kw):
            resumed.append((run_id, kw.get("acknowledge")))
            return {"run_id": run_id, "status": "delivered", "cost_usd": 0.2}
        with mock.patch("shorts.studio.crew.resume", resume):
            return self.tick(now), resumed

    def test_a_paid_for_run_that_broke_is_resumed_instead_of_starting_over(self):
        self.unfinished("20261201-010000-aaaa", "error")
        out, resumed = self.tick_resuming(DAY + datetime.timedelta(hours=1))
        self.assertEqual(resumed, [("20261201-010000-aaaa", True)])
        self.assertEqual((out["action"], out["status"]), ("resumed", "delivered"))
        self.assertEqual(self.ran, [])

    def test_a_cost_andon_is_carried_on_unattended(self):
        self.unfinished("20261201-010000-aaaa", "andon_cost")
        self.assertEqual(self.tick_resuming(DAY + datetime.timedelta(hours=1))[1], [("20261201-010000-aaaa", True)])

    def test_a_run_that_keeps_breaking_is_given_up_for_a_new_one(self):
        self.unfinished("20261201-010000-aaaa", "error", resumes=2)
        out, resumed = self.tick_resuming(DAY + datetime.timedelta(hours=1))
        self.assertEqual((resumed, out["action"]), ([], "ran"))

    def test_finished_or_unresumable_runs_are_left_alone(self):
        for status, orchestration in (("failed_qa", "lean"), ("delivered", "lean"), ("error", "scripted")):
            self.unfinished("20261201-010000-aaaa", status, orchestration)
            self.assertEqual(self.tick_resuming(DAY + datetime.timedelta(hours=1))[1], [])

    def test_no_publish_makes_the_reel_but_posts_nothing(self):
        from shorts.studio import plugins
        seen = {}

        def run(**kw):
            seen["enabled"] = plugins.config()["publish"]["enabled"]
            return {"run_id": "new", "status": "delivered"}
        with mock.patch("shorts.studio.crew.run", run), \
                mock.patch("shorts.ai.registry.spent_today", return_value=0.0):
            from shorts.studio import autopost
            autopost.tick(now=DAY, per_day=6, publish=False, log=lambda *_: None)
        self.assertEqual(seen, {"enabled": False})


class FontFallbackTest(unittest.TestCase):
    def test_without_the_macos_fonts_each_face_uses_the_closest_installed_open_font(self):
        import os
        import tempfile
        from shorts import core
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "truetype", "dejavu"))
        for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSerif-Bold.ttf", "LiberationSans-Bold.ttf"):
            open(os.path.join(tmp, "truetype", "dejavu", name), "w").close()
        with mock.patch.multiple(core, HELV="/nope.ttc", SERIF="/nope.ttf", FONT_DIRS=[tmp], _FOUND={}):
            self.assertTrue(core.font_file("bold").endswith("LiberationSans-Bold.ttf"))
            self.assertTrue(core.font_file("regular").endswith("DejaVuSans.ttf"))
            self.assertTrue(core.font_file("condensed_black").endswith("LiberationSans-Bold.ttf"))
            self.assertTrue(core.font_file("serif").endswith("DejaVuSerif-Bold.ttf"))
        with mock.patch.multiple(core, HELV="/nope.ttc", SERIF="/nope.ttf", FONT_DIRS=[], _FOUND={}):
            with self.assertRaises(OSError):
                core.font_file("bold")


if __name__ == "__main__":
    unittest.main()
