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


class AutopostBase(LearningBase):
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


class AutopostTest(AutopostBase):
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


class EditionsTest(AutopostBase):
    """The daily US editions: morning briefing 07:00, evening briefing 20:00 New York time (weather 07:30, paused)."""

    @staticmethod
    def ny(hour, minute=0, day=DAY.date()):
        """A New York wall-clock time as the job sees it (naive, the machine's local time)."""
        from zoneinfo import ZoneInfo
        at = datetime.datetime.combine(day, datetime.time(hour, minute), ZoneInfo("America/New_York"))
        return at.astimezone().replace(tzinfo=None)

    def edition_run(self, run_id, slug, status, date="2026-12-01", posted=None, resumes=0):
        import json
        import os
        from shorts.studio import memory
        if posted:
            self.published(run_id, run_id, posted=posted)
        os.makedirs(memory.run_dir(run_id), exist_ok=True)
        path = os.path.join(memory.run_dir(run_id), "run.json")
        m = {"run_id": run_id, "page": None, "orchestration": "lean"}
        if os.path.exists(path):
            with open(path) as f:
                m = json.load(f)
        m.update(status=status, edition={"slug": slug, "date": date}, resumes=resumes)
        with open(path, "w") as f:
            json.dump(m, f)

    def editions_tick(self, now, **kw):
        return self.tick(now, editions=True, **kw)

    def test_each_edition_starts_ahead_of_its_new_york_time(self):
        out = self.editions_tick(self.ny(6, 25))
        self.assertEqual(out["edition"], {"slug": "us-morning", "date": "2026-12-01"})
        self.assertEqual(self.ran, [{"edition": {"slug": "us-morning", "date": "2026-12-01"}}])
        self.edition_run("m1", "us-morning", "delivered", posted=self.ny(6, 55))
        self.assertNotIn("edition", self.editions_tick(self.ny(6, 55)))   # weather is paused: a regular reel
        self.assertEqual(self.editions_tick(self.ny(19, 25))["edition"]["slug"], "us-evening")

    def test_new_york_time_follows_daylight_saving(self):
        july = datetime.date(2026, 7, 1)
        self.assertEqual(self.editions_tick(self.ny(6, 25, july))["edition"], {"slug": "us-morning",
                                                                                "date": "2026-07-01"})

    def test_an_edition_is_not_started_early_or_stale(self):
        self.editions_tick(self.ny(6, 10))
        self.editions_tick(self.ny(22, 0))
        self.assertTrue(all("edition" not in kw for kw in self.ran))
        self.assertNotIn("edition", self.editions_tick(self.ny(8, 40)))   # the morning briefing is stale by now

    def test_an_edition_is_made_once_a_day_and_given_up_after_two_failed_runs(self):
        self.edition_run("m1", "us-morning", "delivered", posted=self.ny(6, 55))
        self.assertNotEqual((self.editions_tick(self.ny(6, 45)).get("edition") or {}).get("slug"), "us-morning")
        self.edition_run("e0", "us-evening", "failed_qa")
        self.edition_run("e00", "us-evening", "failed_qa")
        self.assertNotIn("edition", self.editions_tick(self.ny(19, 45)))
        for rid in ("e0", "e00"):
            self.edition_run(rid, "us-evening", "failed_qa", date="2026-11-29")
        self.edition_run("e1", "us-evening", "delivered", date="2026-11-30", posted=self.ny(19, 55, DAY.date() -
                                                                                        datetime.timedelta(days=1)))
        self.assertEqual(self.editions_tick(self.ny(19, 30))["edition"]["slug"], "us-evening")

    def test_an_edition_made_but_not_posted_is_tried_again(self):
        self.edition_run("m1", "us-morning", "delivered")          # QA passed, the upload did not happen
        self.assertEqual(self.editions_tick(self.ny(6, 50))["edition"]["slug"], "us-morning")

    def test_regular_reels_keep_room_for_the_editions_under_facebooks_cap(self):
        from shorts.studio import autopost
        now = DAY + datetime.timedelta(hours=12)
        ok, reason = autopost.due(now, 30, today=10, last24=29, reserved=4, regular24=26)
        self.assertFalse(ok)
        self.assertIn("kept for the daily editions", reason)
        self.assertTrue(autopost.due(now, 30, today=10, last24=28, reserved=4, regular24=25)[0])
        self.assertFalse(autopost.due(now, 30, today=10, last24=30, reserved=4, regular24=25)[0])

    def test_with_editions_on_regular_reels_stop_at_27_in_24_hours(self):
        now = self.ny(12)
        for i in range(27):
            self.published(f"r{i}", str(i), posted=now - datetime.timedelta(hours=23, minutes=-i))
        out = self.editions_tick(now, per_day=30)
        self.assertEqual(out["action"], "idle")
        self.assertIn("27 regular reels", out["reason"])
        self.assertEqual(self.tick(now, per_day=30)["action"], "ran")     # editions off: the full 30 again

    def test_budget_is_held_back_for_editions_still_to_come(self):
        out = self.editions_tick(self.ny(12), spent=8.5, budget=10.0)
        self.assertEqual(out["action"], "idle")
        self.assertIn("edition", out["reason"])
        self.assertEqual(self.editions_tick(self.ny(19, 25), spent=8.5, budget=10.0)["edition"]["slug"], "us-evening")

    def test_an_editions_broken_run_is_resumed_only_for_that_edition(self):
        self.edition_run("20261201-111500-aaaa", "us-morning", "error")
        out, resumed = self.tick_resuming(self.ny(6, 40))
        self.assertEqual(resumed, [])                   # without editions on, it is never a regular reel
        self.assertEqual(out["action"], "ran")
        with mock.patch("shorts.studio.crew.resume", lambda rid, **kw: {"run_id": rid, "status": "delivered"}):
            out = self.editions_tick(self.ny(6, 40))
        self.assertEqual((out["action"], out["run_id"]), ("resumed", "20261201-111500-aaaa"))

    def test_a_manual_run_makes_the_named_edition_now(self):
        out = self.tick(self.ny(14), edition="us-weather")
        self.assertEqual(out["edition"], {"slug": "us-weather", "date": "2026-12-01"})

    def test_an_edition_run_works_to_its_own_beat_runtime_and_subject(self):
        from shorts.studio import editions, plugins
        rec = {"slug": "us-weather", "date": "2026-12-01"}
        with editions.activate(rec):
            cfg = plugins.config()
            self.assertIn("regional", cfg["page"]["beat"])
            self.assertEqual(cfg["edition"]["runtime_s"], [45, 60])
            self.assertEqual(editions.fit(81, cfg["edition"]), 60)
            self.assertEqual(cfg["region"], "US")
        self.assertIsNone(plugins.config().get("edition"))
        self.assertEqual(editions.topic(rec), "United States weather forecast today")
        self.assertIsNone(editions.topic({"slug": "us-morning", "date": "2026-12-01"}))


class RundownTest(unittest.TestCase):
    def test_quick_hits_skip_the_lead_and_repeats_and_drop_the_outlet_tail(self):
        from shorts.studio import rundown
        by_id = {0: {"title": "Fed holds rates steady - Reuters"}, 1: {"title": "Fed holds rates, signals cuts"}}
        candidates = [
            {"topic": "US news", "headlines": [{"id": 0, "title": "Fed holds rates steady - Reuters", "source": "Reuters"}]},
            {"topic": "economy", "headlines": [{"id": 2, "title": "Fed holds rates steady as expected", "source": "AP"},
                                               {"id": 3, "title": "Egg recall widens to 12 states - CBS News",
                                                "source": "CBS News", "date": "Dec 1"}]},
            {"topic": "recalls", "headlines": [{"id": 4, "title": "Egg recall widens across 12 states", "source": "NBC"}]},
            {"topic": "travel", "headlines": [{"id": 5, "title": "Storm grounds flights at three hubs", "source": "AP"}]},
        ]
        hits = rundown.pick(candidates, by_id, {"topic": "Fed rates", "headline_ids": [0, 1]}, 3)
        self.assertEqual([(h["n"], h["title"]) for h in hits],
                         [(2, "Egg recall widens to 12 states"), (3, "Storm grounds flights at three hubs")])

    def test_the_evening_kicker_comes_from_its_own_search_and_is_told_last(self):
        from shorts.studio import rundown
        kicker = "inspiring human interest story"
        candidates = [
            {"topic": kicker, "headlines": [{"id": 0, "title": "Teen rebuilds town library - AP", "source": "AP"}]},
            {"topic": "US news", "headlines": [{"id": 1, "title": "Senate passes budget deal", "source": "NBC"}]},
            {"topic": "markets", "headlines": [{"id": 2, "title": "Stocks close at record high", "source": "CNBC"}]},
            {"topic": "tomorrow", "headlines": [{"id": 3, "title": "Jobs report due Friday", "source": "CBS"}]},
        ]
        hits = rundown.pick(candidates, {}, {"topic": "Fed rates", "headline_ids": []}, 2, kicker)
        self.assertEqual([(h["n"], h["title"], h.get("kicker", False)) for h in hits],
                         [(2, "Senate passes budget deal", False), (3, "Stocks close at record high", False),
                          (4, "Teen rebuilds town library", True)])
        self.assertTrue(rundown.add_facts({"facts": []}, hits)["facts"][-1]["kicker"])
        # The kicker search never supplies a quick hit, and is no kicker when it already is the lead.
        lead_is_kicker = rundown.pick(candidates, {}, {"topic": kicker, "headline_ids": [0]}, 3, kicker)
        self.assertEqual([h.get("kicker", False) for h in lead_is_kicker], [False, False, False])

    def test_each_edition_has_its_own_running_order(self):
        from shorts.studio import editions, rundown
        morning = rundown.outline(editions.find("us-morning")["rundown"])
        evening = rundown.outline(editions.find("us-evening")["rundown"])
        self.assertIn("BY THE NUMBERS", morning)
        self.assertIn("what to watch today", morning)
        self.assertNotIn("KICKER", morning)
        for part in ("WHAT CHANGED TODAY", "WHY IT MATTERS", "KICKER", "what to watch tomorrow"):
            self.assertIn(part, evening)
        self.assertLess(evening.index("quick hits"), evening.index("KICKER"))
        self.assertLess(evening.index("KICKER"), evening.index("the close"))
        with editions.activate({"slug": "us-evening", "date": "2026-12-01"}):
            from shorts.studio import plugins
            self.assertEqual(plugins.config()["page"]["queries"][-1], "inspiring human interest story")

    def test_beats_are_assigned_to_stories_by_the_facts_they_cite_and_renumbered_without_gaps(self):
        from shorts.studio import rundown
        hits = [{"n": 2, "title": "Egg recall widens to 12 states", "source": "CBS News", "date": ""},
                {"n": 3, "title": "Storm grounds flights", "source": "AP", "date": ""}]
        dossier = rundown.add_facts({"facts": [{"id": "F1", "claim": "Fed holds"}]}, hits)
        self.assertEqual([f["id"] for f in dossier["facts"]], ["F1", "F2", "F3"])
        self.assertEqual(rundown.add_facts(dossier, hits[:1])["facts"][-1]["id"], "F2")   # replaced, not doubled
        beats = [{"kind": "hook", "fact_ids": ["F1"]}, {"kind": "text", "fact_ids": ["F1"]}, {"kind": "text"},
                 {"kind": "text", "fact_ids": ["F3"]}, {"kind": "end", "section": "ending", "fact_ids": ["F1"]}]
        told = rundown.assign(beats, dossier["facts"])
        self.assertEqual([b["story"] for b in told], [0, 1, 1, 3, 0])
        edition = {"slug": "us-evening", "label": "Tonight", "theme": "news_night", "date": "2026-12-01"}
        beats, fields = rundown.finish(edition, told, {"straps": ["Fed holds rates steady.", "Eggs", "Storm grounds "
                                                                  "flights at three major airport hubs"]},
                                       {"topic": "Fed", "rundown": hits})
        # The skipped hit leaves no gap in the counter; straps stay aligned with brief.rundown, so hit 3 keeps its own.
        self.assertEqual([b["story"] for b in beats], [0, 1, 1, 2, 0])
        self.assertEqual(fields, {"theme": "news_night", "edition": {
            "slug": "us-evening", "label": "Tonight", "dateline": "TUE, DEC 1",
            "stories": ["Fed holds rates steady", "Storm grounds flights at three major"]}})
