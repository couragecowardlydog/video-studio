"""Operator tests: running many Facebook pages from one dashboard. Written before the code they exercise."""
import datetime
import json
import os
import unittest
from unittest import mock

from shorts.studio import memory, pages, plugins

try:
    from tests.test_studio import HEADLINES, FakeAI, FakePublisher, StudioTestBase  # noqa: F401
except ImportError:                                   # discovered with -s tests
    from test_studio import HEADLINES, FakeAI, FakePublisher, StudioTestBase  # noqa: F401


class OperatorBase(StudioTestBase):
    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ)                    # connecting a page writes to the environment
        env.start()
        self.addCleanup(env.stop)
        self.env_file = os.path.join(self.tmp, ".env")
        self.configure(pages_dir=os.path.join(self.tmp, "pages"), env_file=self.env_file)

    def make_page(self, slug="sports", **over):
        return pages.save(slug, {"name": slug.title(), **over})

    def write_run(self, run_id, page=None, status="delivered", **manifest):
        folder = memory.run_dir(run_id)
        os.makedirs(folder, exist_ok=True)
        m = {"run_id": run_id, "page": page, "status": status, "cost_usd": 0.1,
             "brief": {"topic": f"topic {run_id}"}, "orchestration": "lean", **manifest}
        with open(os.path.join(folder, "run.json"), "w") as f:
            json.dump(m, f)
        memory.append({"run_id": run_id, "page": page, "status": status, "cost_usd": m["cost_usd"],
                       "topic": m["brief"]["topic"], "at": manifest.get("started", "2026-12-01T09:00:00")})
        return m


class EnvFileTest(OperatorBase):
    def test_keys_are_added_and_replaced_without_touching_anything_else(self):
        from shorts.studio import envfile
        with open(self.env_file, "w") as f:
            f.write("# keys\nOPENAI_API_KEY=sk-1\nMETA_PAGE_ID_SPORTS=old\n")
        with mock.patch.dict(os.environ, {}, clear=False):
            envfile.set_values(self.env_file, {"META_PAGE_ID_SPORTS": "123", "META_PAGE_TOKEN_SPORTS": "tok"})
            self.assertEqual(os.environ["META_PAGE_TOKEN_SPORTS"], "tok")
        text = open(self.env_file).read()
        self.assertEqual(text, "# keys\nOPENAI_API_KEY=sk-1\nMETA_PAGE_ID_SPORTS=123\nMETA_PAGE_TOKEN_SPORTS=tok\n")
        self.assertEqual(os.stat(self.env_file).st_mode & 0o077, 0)               # only the owner can read it

    def test_keys_are_removed_and_a_newline_in_a_value_is_refused(self):
        from shorts.studio import envfile
        with open(self.env_file, "w") as f:
            f.write("A=1\nB=2\n")
        with mock.patch.dict(os.environ, {"B": "2"}):
            envfile.unset(self.env_file, ["B"])
            self.assertNotIn("B", os.environ)
        self.assertEqual(open(self.env_file).read(), "A=1\n")
        with self.assertRaises(ValueError):
            envfile.set_values(self.env_file, {"C": "x\nD=evil"})
        with self.assertRaises(ValueError):
            envfile.set_values(self.env_file, {"not valid": "x"})


class FacebookConnectTest(OperatorBase):
    def setUp(self):
        super().setUp()
        from shorts.studio.adapters import facebook_reels
        self.fb, self.sent = facebook_reels, []

    def graph(self, replies):
        def fake(url, **kw):
            self.sent.append(url)
            return replies.pop(0)
        return mock.patch.object(self.fb, "_http", fake)

    def test_the_pages_a_user_manages_are_listed_with_their_own_tokens(self):
        reply = {"data": [{"id": "11", "name": "Pitch Report", "category": "Sports", "access_token": "tok-a"},
                          {"id": "22", "name": "Screen Talk", "access_token": "tok-b"}]}
        with self.graph([reply]):
            found = self.fb.list_pages("user-token")
        self.assertEqual([(p["id"], p["name"], p["token"]) for p in found],
                         [("11", "Pitch Report", "tok-a"), ("22", "Screen Talk", "tok-b")])
        self.assertIn("/me/accounts", self.sent[0])
        self.assertTrue(self.sent[0].startswith("https://graph.facebook.com/"))

    def test_the_graph_address_is_configurable_for_a_stand_in_server(self):
        self.configure(publish={"graph_url": "http://127.0.0.1:9"})
        with self.graph([{"data": []}]):
            self.fb.list_pages("t")
        self.assertTrue(self.sent[0].startswith("http://127.0.0.1:9/"))

    def test_a_page_token_is_checked_against_its_page_before_it_is_kept(self):
        with self.graph([{"id": "11", "name": "Pitch Report"}]):
            self.assertEqual(self.fb.verify("11", "tok"), "Pitch Report")
        with self.graph([{"id": "99", "name": "Other"}]), self.assertRaises(self.fb.FacebookError):
            self.fb.verify("11", "tok")

    def test_connecting_a_page_stores_its_credentials_in_env_and_disconnecting_removes_them(self):
        self.make_page("sports")
        with mock.patch.dict(os.environ, {}):
            pages.connect("sports", "11", "tok-a")
            self.assertTrue(pages.credentials(pages.load("sports")))
            self.assertIn("META_PAGE_ID_SPORTS=11", open(self.env_file).read())
            self.assertEqual(pages.load("sports")["facebook_page"], {"id": "11", "connected": True})
            pages.disconnect("sports")
            self.assertFalse(pages.credentials(pages.load("sports")))
        self.assertNotIn("tok-a", open(self.env_file).read())


class PageOperationsTest(OperatorBase):
    def test_a_page_can_be_scheduled_paused_and_given_a_topic_queue_and_a_cost_cap(self):
        page = pages.save("sports", {"name": "Pitch Report", "paused": True, "run_budget_usd": 0.8,
                                     "schedule": {"enabled": True, "times": ["18:30", "09:00", "09:00"]},
                                     "queue": ["  Derby  preview ", "", "Cup draw"]})
        self.assertEqual((page["paused"], page["run_budget_usd"]), (True, 0.8))
        self.assertEqual(page["schedule"], {"enabled": True, "times": ["09:00", "18:30"]})
        self.assertEqual(page["queue"], ["Derby preview", "Cup draw"])
        plain = pages.save("plain", {"name": "Plain"})
        self.assertEqual((plain["paused"], plain["run_budget_usd"], plain["queue"], plain["schedule"]),
                         (False, None, [], {"enabled": False, "times": []}))

    def test_bad_schedules_queues_and_caps_are_refused(self):
        for bad in ({"schedule": {"enabled": True, "times": ["25:00"]}}, {"schedule": {"times": ["9am"]}},
                    {"schedule": {"times": [f"0{i}:00" for i in range(7)]}}, {"schedule": {"color": 1}},
                    {"queue": ["x"] * 51}, {"run_budget_usd": -1}, {"run_budget_usd": "lots"}):
            with self.assertRaises(pages.PageError, msg=str(bad)):
                pages.validate("p", {"name": "P", **bad})

    def test_the_cost_cap_becomes_the_runs_budget_and_other_pages_keep_the_studio_default(self):
        pages.save("sports", {"name": "S", "run_budget_usd": 0.75})
        pages.save("plain", {"name": "P"})
        with pages.activate("sports"):
            self.assertEqual(plugins.config()["run_budget_usd"], 0.75)
        with pages.activate("plain"):
            self.assertEqual(plugins.config()["run_budget_usd"], plugins.DEFAULTS["run_budget_usd"])


NOW = datetime.datetime(2026, 12, 1, 10, 0)


class InboxTest(OperatorBase):
    def items(self, dismissed=()):
        from shorts.studio import inbox
        return inbox.build(pages.all_pages(), memory.folders(), NOW, dismissed)

    def kinds(self, **kw):
        return [(i["kind"], i.get("run_id") or i["page"]) for i in self.items(**kw)]

    def test_what_needs_the_operator_comes_first_in_the_order_money_and_time_matter(self):
        self.make_page("sports")
        pages.connect("sports", "11", "tok")
        self.write_run("20261201-080000-a", "sports", "delivered", publish={"status": "draft"})
        self.write_run("20261201-081000-b", "sports", "delivered")
        self.write_run("20261201-082000-c", "sports", "no_facts", reason="no verifiable facts")
        self.write_run("20261201-083000-d", "sports", "andon_cost")
        self.write_run("20261201-084000-e", "sports", "awaiting_approval")
        self.assertEqual(self.kinds(), [("approve", "20261201-084000-e"), ("cost", "20261201-083000-d"),
                                        ("post", "20261201-081000-b"), ("stopped", "20261201-082000-c"),
                                        ("draft", "20261201-080000-a")])

    def test_a_failed_post_says_why_and_a_posted_video_needs_nothing(self):
        self.make_page("sports")
        pages.connect("sports", "11", "tok")
        self.write_run("20261201-080000-a", "sports", "delivered", publish={"status": "failed", "detail": "token expired"})
        self.write_run("20261201-081000-b", "sports", "delivered", publish={"status": "published"})
        self.assertEqual([(i["kind"], i["detail"]) for i in self.items()], [("post", "token expired")])

    def test_old_runs_dismissed_runs_and_pages_that_do_not_post_stay_out(self):
        self.make_page("sports")
        pages.connect("sports", "11", "tok")
        pages.save("quiet", {"name": "Quiet", "publish": {"enabled": False}})
        self.write_run("20261120-080000-a", "sports", "error", reason="boom")            # too old to nag about
        self.write_run("20261201-081000-b", "sports", "error", reason="boom")
        self.write_run("20261201-082000-c", "quiet", "delivered")                       # this page never posts
        self.assertEqual(self.kinds(dismissed=["20261201-081000-b"]), [])
        self.assertEqual(self.kinds(), [("stopped", "20261201-081000-b")])

    def test_a_page_that_cannot_post_yet_asks_to_be_connected_unless_it_is_paused(self):
        self.make_page("sports")
        pages.save("later", {"name": "Later", "paused": True})
        self.assertEqual(self.kinds(), [("connect", "sports")])
        pages.connect("sports", "11", "tok")
        self.assertEqual(self.kinds(), [])

    def test_a_running_run_is_not_an_attention_item(self):
        self.make_page("sports")
        pages.connect("sports", "11", "tok")
        self.write_run("20261201-084000-e", "sports", "running")
        self.assertEqual(self.kinds(), [])


class SchedulerTest(OperatorBase):
    def setUp(self):
        super().setUp()
        from shorts.studio import scheduler
        self.s, self.started = scheduler, []
        self.make_page("sports", schedule={"enabled": True, "times": ["09:00", "18:00"]}, queue=["Derby", "Cup draw"])
        self.make_page("films", schedule={"enabled": True, "times": ["09:30"]})

    def tick(self, now=NOW, **kw):
        def start(slug, topic):
            self.started.append((slug, topic))
            return f"job-{len(self.started)}"
        return self.s.tick(now, start, **kw)

    def test_nothing_starts_until_autopilot_is_switched_on(self):
        self.tick()
        self.assertEqual(self.started, [])
        self.s.set_autopilot(True)
        self.assertTrue(self.s.state()["autopilot"])
        self.tick()
        self.assertEqual(sorted(self.started), [("films", None), ("sports", "Derby")])

    def test_a_slot_runs_once_and_uses_up_one_queued_topic(self):
        self.s.set_autopilot(True)
        self.tick()
        self.tick(NOW + datetime.timedelta(minutes=5))
        self.assertEqual(len(self.started), 2)
        self.assertEqual(pages.load("sports")["queue"], ["Cup draw"])
        self.tick(NOW.replace(hour=18, minute=1))
        self.assertIn(("sports", "Cup draw"), self.started)
        self.assertEqual(pages.load("sports")["queue"], [])

    def test_a_slot_missed_while_the_console_was_off_is_skipped_not_run_late(self):
        self.s.set_autopilot(True)
        log = self.tick(NOW.replace(hour=12, minute=30))
        self.assertEqual(self.started, [])
        self.assertEqual({e["action"] for e in log}, {"missed"})
        self.tick(NOW.replace(hour=12, minute=45))
        self.assertEqual(self.s.state()["log"][-1]["action"], "missed")
        self.assertEqual(len([e for e in self.s.state()["log"] if e["page"] == "films"]), 1)   # logged once

    def test_several_overdue_slots_make_one_run_not_a_burst(self):
        self.s.set_autopilot(True)
        pages.save("sports", {**{k: v for k, v in pages.load("sports").items() if k not in ("slug", "facebook_page")},
                              "schedule": {"enabled": True, "times": ["09:00", "09:30", "09:45"]}})
        self.tick()
        self.assertEqual([s for s in self.started if s[0] == "sports"], [("sports", "Derby")])

    def test_a_busy_page_waits_for_its_slot_and_a_spent_budget_skips_it(self):
        self.s.set_autopilot(True)
        self.tick(running={"sports"})
        self.assertEqual(self.started, [("films", None)])
        self.tick(NOW + datetime.timedelta(minutes=1))                           # sports is free now: it still runs
        self.assertIn(("sports", "Derby"), self.started)
        self.s.set_autopilot(True)
        log = self.tick(NOW.replace(hour=18, minute=1), spent=2.0, budget=2.0)
        self.assertEqual([e["action"] for e in log if e["page"] == "sports"], ["budget"])
        self.assertEqual(len(self.started), 2)

    def test_paused_pages_and_pages_without_a_schedule_never_run(self):
        self.s.set_autopilot(True)
        pages.save("sports", {"name": "Sports", "paused": True, "schedule": {"enabled": True, "times": ["09:00"]}})
        pages.save("films", {"name": "Films", "schedule": {"enabled": False, "times": ["09:30"]}})
        self.tick()
        self.assertEqual(self.started, [])

    def test_the_next_slot_is_shown_for_pages_that_will_run(self):
        pages_by = {p["slug"]: p for p in pages.all_pages()}
        self.assertEqual(self.s.next_slot(pages_by["sports"], NOW), "18:00")
        self.assertEqual(self.s.next_slot(pages_by["films"], NOW), "09:30 tomorrow")
        self.assertIsNone(self.s.next_slot(pages.save("p", {"name": "P"}), NOW))

    def test_yesterdays_bookkeeping_is_dropped_and_dismissals_are_kept(self):
        self.s.set_autopilot(True)
        self.tick(NOW - datetime.timedelta(days=1))
        self.tick()
        self.assertEqual(list(self.s.state()["fired"]["films"]), ["2026-12-01"])
        self.s.dismiss("20261201-081000-b")
        self.assertEqual(self.s.state()["dismissed"], ["20261201-081000-b"])


class StudioSettingsTest(OperatorBase):
    def setUp(self):
        super().setUp()
        self.studio, self.ai_json = os.path.join(self.tmp, "studio.json"), os.path.join(self.tmp, "ai.json")
        with open(self.ai_json, "w") as f:
            f.write('{\n  "daily_budget_usd": 2.0,\n  "providers": {}\n}\n')
        env = mock.patch.dict(os.environ, {"STUDIO_CONFIG": self.studio, "AI_CONFIG": self.ai_json})
        env.start()
        self.addCleanup(env.stop)

    def test_settings_are_read_from_the_live_config_and_the_ledger(self):
        from shorts.studio import settings
        got = settings.get()
        self.assertEqual((got["orchestration"], got["approve_script"]), ("scripted", True))
        self.assertEqual(got["daily_budget_usd"], 100)                      # the test base config
        self.assertIn("spent_today", got)

    def test_saving_changes_the_next_runs_and_keeps_other_settings_in_the_file(self):
        from shorts.studio import settings
        with open(self.studio, "w") as f:
            json.dump({"channel": "Mine", "lean": {"andon_ratio": 3.0}}, f)
        settings.save({"orchestration": "lean", "approve_script": False, "daily_budget_usd": 5})
        saved = json.load(open(self.studio))
        self.assertEqual((saved["channel"], saved["orchestration"], saved["lean"]),
                         ("Mine", "lean", {"andon_ratio": 3.0, "approve_script": False}))
        self.assertIn('"daily_budget_usd": 5.0,', open(self.ai_json).read())
        self.assertEqual(json.load(open(self.ai_json))["providers"], {})
        self.assertEqual(plugins.config()["orchestration"], "lean")
        from shorts import ai
        self.assertEqual(ai.registry._config()["daily_budget_usd"], 5.0)

    def test_nonsense_settings_are_refused_and_change_nothing(self):
        from shorts.studio import settings
        for bad in ({"orchestration": "chaos"}, {"daily_budget_usd": -1}, {"daily_budget_usd": "x"}, {"nope": 1}):
            with self.assertRaises(ValueError, msg=str(bad)):
                settings.save(bad)
        self.assertFalse(os.path.exists(self.studio))


class ConsoleTest(OperatorBase):
    """The dashboard is the CLI's functions behind a local JSON API; it must also refuse other websites."""

    def setUp(self):
        super().setUp()
        import http.client
        import http.server
        import threading
        from shorts.studio import console
        self.console, self.http = console, http.client
        patch = mock.patch.object(console, "JOBS", console.Jobs())
        patch.start()
        self.addCleanup(patch.stop)
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), console.Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, method, path, body=None, **headers):
        conn = self.http.HTTPConnection("127.0.0.1", self.port)
        base = {"Content-Type": "application/json", **headers}
        conn.request(method, path, json.dumps(body) if body is not None else None, base)
        r = conn.getresponse()
        raw = r.read()
        conn.close()
        return r.status, (json.loads(raw) if r.getheader("Content-Type", "").startswith("application/json") else raw)

    def spawned(self):
        """Patch the child process: returns the Popen mock; each start is one call."""
        patch = mock.patch.object(self.console.subprocess, "Popen")
        popen = patch.start()
        self.addCleanup(patch.stop)
        popen.return_value.poll.return_value = None
        popen.return_value.pid = 4242
        return popen

    def cli(self, popen, n=-1):
        return popen.call_args_list[n][0][0][3:]

    def test_pages_are_created_listed_edited_and_deleted_through_the_api(self):
        code, page = self.call("POST", "/api/pages", {"slug": "sports", "name": "Pitch Report", "archetypes": ["sport"]})
        self.assertEqual((code, page["publish"]["token_env"]), (201, "META_PAGE_TOKEN_SPORTS"))
        self.assertEqual(self.call("POST", "/api/pages", {"slug": "sports", "name": "x"})[0], 400)       # duplicate
        self.assertEqual(self.call("PUT", "/api/pages/sports", {"region": "gb"})[1]["region"], "GB")
        code, state = self.call("GET", "/api/state")
        self.assertEqual([p["slug"] for p in state["pages"]], ["sports"])
        self.assertEqual(state["pages"][0]["archetypes"], ["sport"])                 # a partial edit keeps the rest
        self.assertEqual(self.call("PUT", "/api/pages/nope", {"name": "x"})[0], 400)
        self.assertEqual(self.call("DELETE", "/api/pages/sports")[0], 200)
        self.assertEqual(self.call("GET", "/api/state")[1]["pages"], [])

    def test_requests_from_other_hosts_or_websites_are_refused(self):
        self.assertEqual(self.call("GET", "/api/state", Host="evil.test")[0], 403)
        self.assertEqual(self.call("POST", "/api/pages", {"slug": "x", "name": "x"}, Origin="http://evil.test")[0], 403)
        self.assertEqual(self.call("GET", "/api/state", Host=f"localhost:{self.port}")[0], 200)
        conn = self.http.HTTPConnection("127.0.0.1", self.port)
        conn.request("POST", "/api/pages", "slug=x", {"Content-Type": "text/plain"})
        self.assertEqual(conn.getresponse().status, 400)                       # a form post cannot create a page

    def test_only_a_runs_deliverables_are_served_with_range_support(self):
        folder = memory.run_dir("r1")
        os.makedirs(folder)
        for name, data in (("video.mp4", b"0123456789"), ("run.json", b"{}")):
            with open(os.path.join(folder, name), "wb") as f:
                f.write(data)
        code, body = self.call("GET", "/files/r1/video.mp4", Range="bytes=2-4")
        self.assertEqual((code, body), (206, b"234"))
        self.assertEqual(self.call("GET", "/files/r1/run.json")[0], 404)
        self.assertEqual(self.call("GET", "/files/..%2f/video.mp4")[0], 400)

    def test_a_run_is_the_cli_for_that_page_and_a_page_runs_one_job_at_a_time(self):
        self.make_page("sports")
        popen = self.spawned()
        code, _ = self.call("POST", "/api/runs", {"page": "sports", "topic": "derby", "mode": "lean", "render": False})
        self.assertEqual(code, 202)
        self.assertEqual(self.cli(popen), ["run", "--page", "sports", "--mode", "lean", "--topic", "derby", "--no-render"])
        self.assertEqual(self.call("POST", "/api/runs", {"page": "sports"})[0], 400)
        self.assertEqual(self.call("POST", "/api/runs", {"page": "sports", "mode": "x"})[0], 400)

    def test_every_active_page_can_be_started_at_once_but_paused_and_busy_ones_are_left_alone(self):
        for slug in ("a", "b", "c"):
            self.make_page(slug, paused=slug == "c")
        popen = self.spawned()
        self.call("POST", "/api/runs", {"page": "a"})
        code, out = self.call("POST", "/api/runs/all", {})
        self.assertEqual((code, out["started"], sorted(out["skipped"])), (202, ["b"], ["a", "c"]))
        self.assertEqual(popen.call_count, 2)

    def test_jobs_survive_a_console_restart_and_still_block_their_page(self):
        self.make_page("sports")
        self.spawned()
        self.call("POST", "/api/runs", {"page": "sports"})
        with mock.patch.object(self.console, "JOBS", self.console.Jobs()), \
                mock.patch.object(self.console, "_alive", return_value=True):
            jobs = self.call("GET", "/api/state")[1]["jobs"]
            self.assertEqual([(j["page"], j["status"]) for j in jobs], [("sports", "running")])
            self.assertEqual(self.call("POST", "/api/runs", {"page": "sports"})[0], 400)
        with mock.patch.object(self.console, "JOBS", self.console.Jobs()), \
                mock.patch.object(self.console, "_alive", return_value=False):
            self.assertEqual(self.call("GET", "/api/state")[1]["jobs"][0]["status"], "finished")

    def test_reviewing_a_script_shows_it_and_approving_or_sending_it_back_runs_the_cli(self):
        self.make_page("sports")
        self.write_run("20261201-084000-e", "sports", "awaiting_approval")
        with open(os.path.join(memory.run_dir("20261201-084000-e"), "script.md"), "w") as f:
            f.write("# Derby night\n1. They met again.\n")
        detail = self.call("GET", "/api/runs/20261201-084000-e")[1]
        self.assertIn("Derby night", detail["script"])
        popen = self.spawned()
        self.assertEqual(self.call("POST", "/api/runs/20261201-084000-e/approve", {})[0], 202)
        self.assertEqual(self.cli(popen), ["approve", "20261201-084000-e"])
        self.console.JOBS = self.console.Jobs()
        self.assertEqual(self.call("POST", "/api/runs/20261201-084000-e/reject", {})[0], 400)       # a note is required
        self.assertEqual(self.call("POST", "/api/runs/20261201-084000-e/reject", {"note": "open with the 40% figure"})[0], 202)
        self.assertEqual(self.cli(popen), ["reject", "20261201-084000-e", "--note", "open with the 40% figure"])

    def test_failed_runs_are_retried_cost_stops_are_acknowledged_and_posts_can_be_drafted(self):
        self.make_page("sports")
        self.write_run("20261201-084000-e", "sports", "failed_render")
        self.write_run("20261201-085000-f", "sports", "andon_cost")
        self.write_run("20261201-086000-g", "sports", "delivered")
        popen = self.spawned()
        for run_id, action, expected in (("20261201-084000-e", "retry", ["resume", "20261201-084000-e"]),
                                         ("20261201-085000-f", "continue", ["resume", "20261201-085000-f", "--continue"]),
                                         ("20261201-086000-g", "draft", ["publish", "20261201-086000-g", "--draft"])):
            self.console.JOBS = self.console.Jobs()
            self.assertEqual(self.call("POST", f"/api/runs/{run_id}/{action}", {})[0], 202, action)
            self.assertEqual(self.cli(popen), expected)

    def test_the_inbox_lists_what_needs_attention_and_dismissing_clears_it(self):
        page = self.make_page("sports")
        self.call("POST", "/api/pages/sports/disconnect", {})
        self.write_run(f"{datetime.datetime.now():%Y%m%d-%H%M%S}-aaaa", "sports", "no_facts", reason="no facts")
        inbox = self.call("GET", "/api/state")[1]["inbox"]
        self.assertEqual([i["kind"] for i in inbox], ["stopped", "connect"])
        self.assertEqual(self.call("POST", f"/api/runs/{inbox[0]['run_id']}/dismiss", {})[0], 200)
        self.assertEqual([i["kind"] for i in self.call("GET", "/api/state")[1]["inbox"]], ["connect"])

    def test_a_facebook_page_is_picked_from_the_users_pages_and_its_token_never_reaches_the_browser(self):
        from shorts.studio.adapters import facebook_reels as fb
        self.make_page("sports")
        accounts = {"data": [{"id": "11", "name": "Pitch Report", "category": "Sports", "access_token": "SECRET-PAGE-TOKEN"}]}
        calls = []

        def fake(url, **kw):
            calls.append(url)
            return accounts if "/me/accounts" in url else {"id": "11", "name": "Pitch Report"}
        with mock.patch.object(fb, "_http", fake), mock.patch.dict(os.environ, {"META_USER_TOKEN": "user-token"}):
            code, listed = self.call("POST", "/api/facebook/accounts", {})
            self.assertEqual((code, listed), (200, [{"id": "11", "name": "Pitch Report", "category": "Sports"}]))
            code, page = self.call("POST", "/api/pages/sports/connect", {"facebook_page_id": "11"})
            self.assertEqual((code, page["facebook_page"]["connected"], page["facebook_page"]["name"]), (200, True, "Pitch Report"))
            self.assertNotIn("SECRET", json.dumps(self.call("GET", "/api/state")[1]))
            self.assertEqual(self.call("POST", "/api/pages/sports/connect", {"facebook_page_id": "999"})[0], 400)
        self.assertIn("META_PAGE_TOKEN_SPORTS=SECRET-PAGE-TOKEN", open(self.env_file).read())

    def test_a_page_token_can_be_pasted_when_there_is_no_user_token_and_a_wrong_one_is_refused(self):
        from shorts.studio.adapters import facebook_reels as fb
        self.make_page("sports")
        with mock.patch.dict(os.environ, {"META_USER_TOKEN": ""}):
            self.assertEqual(self.call("POST", "/api/facebook/accounts", {})[0], 400)
        with mock.patch.object(fb, "_http", lambda url, **kw: {"id": "11", "name": "Pitch Report"}):
            self.assertEqual(self.call("POST", "/api/pages/sports/connect", {"facebook_page_id": "11", "page_token": "t"})[0], 200)
            self.assertEqual(self.call("POST", "/api/pages/sports/connect", {"facebook_page_id": "12", "page_token": "t"})[0], 400)

    def test_studio_settings_and_autopilot_are_changed_from_the_dashboard(self):
        studio = os.path.join(self.tmp, "studio.json")
        ai_json = os.path.join(self.tmp, "ai.json")
        with open(ai_json, "w") as f:
            f.write('{"daily_budget_usd": 2.0}')
        with mock.patch.dict(os.environ, {"STUDIO_CONFIG": studio, "AI_CONFIG": ai_json}):
            code, got = self.call("PUT", "/api/settings", {"orchestration": "lean", "daily_budget_usd": 3})
            self.assertEqual((code, got["orchestration"], got["daily_budget_usd"]), (200, "lean", 3.0))
            self.assertEqual(self.call("PUT", "/api/settings", {"orchestration": "chaos"})[0], 400)
        self.assertEqual(self.call("POST", "/api/autopilot", {"on": True})[1], {"autopilot": True})
        state = self.call("GET", "/api/state")[1]
        self.assertEqual((state["autopilot"]["on"], state["settings"]["orchestration"]), (True, "lean"))

    def test_the_autopilot_tick_starts_due_pages_with_their_queued_topic_and_spends_within_the_budget(self):
        self.make_page("sports", schedule={"enabled": True, "times": ["09:00"]}, queue=["Derby"])
        popen = self.spawned()
        from shorts.studio import scheduler
        scheduler.set_autopilot(True)
        self.console.autopilot_tick(datetime.datetime(2026, 12, 1, 9, 5))
        self.assertEqual(self.cli(popen), ["run", "--page", "sports", "--mode", "scripted", "--topic", "Derby"])
        self.assertEqual(self.call("GET", "/api/state")[1]["autopilot"]["log"][-1]["action"], "started")


if __name__ == "__main__":
    unittest.main()
