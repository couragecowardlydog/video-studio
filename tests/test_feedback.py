"""Cost-free exports: exact day boundaries, failed scores, log feedback and safe instruction packets."""
import argparse
import datetime
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from shorts.studio import feedback


class FeedbackTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def manifest(self, run_id, at, **extra):
        row = {"run_id": run_id, "started": "2026-12-01T22:00:00", "finished": at,
               "status": "rejected_script", "cost_usd": 0.5,
               "review": {"weighted": 6.68, "scores": {"hook": 6},
                          "issues": [{"problem": "Opening hides the subject", "fix": "Name it first"}]},
               "gates": [{"gate": "script.critic_score", "ok": False, "threshold": 7,
                          "value": 6.68, "severity": "block"}], **extra}
        path = self.root / "runs" / run_id / "run.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(row))
        return row

    def test_daily_boundaries_use_local_finished_time_and_include_resumed_runs_once(self):
        self.manifest("before", "2026-12-01T18:29:59+00:00")
        self.manifest("start", "2026-12-01T18:30:00+00:00", resumes=1)
        self.manifest("last", "2026-12-02T23:59:59")
        self.manifest("after", "2026-12-03T00:00:00")
        rows = feedback.collect(self.root, day=datetime.date(2026, 12, 2))
        self.assertEqual([r["run_id"] for r in rows], ["last", "start"])
        self.assertEqual(rows[1]["critic"]["weighted"], 6.68)
        since = feedback.timestamp("2026-12-02T23:59:00").timestamp()
        self.assertEqual([r["run_id"] for r in feedback.collect(self.root, since=since)], ["after", "last"])

    def test_failed_tests_are_published_without_a_video_or_ai_run_and_credentials_are_redacted(self):
        log = self.root / "pipeline.log"
        log.write_text("FAIL: cached insight\nAssertionError: False is not true\n"
                       "credential=opaque-private-value\nAuthorization: Bearer abcdefghijkl\n")
        args = argparse.Namespace(state=str(self.root), since=0, log=str(log),
                                  output=str(self.root / "feedback" / "123.json"),
                                  markdown=str(self.root / "feedback.md"))
        with mock.patch.dict(os.environ, {"GITHUB_RUN_ID": "123", "PASS_STATUS": "failure",
                                          "REDACTION_SECRETS": '{"PEXELS_API_KEY":"opaque-private-value"}'}):
            feedback.publish(args)
        record = json.loads(Path(args.output).read_text())
        self.assertEqual(record["runs"], [])
        self.assertEqual(record["status"], "failure")
        for path in (args.output, args.markdown):
            text = Path(path).read_text()
            self.assertIn("AssertionError", text)
            self.assertNotIn("opaque-private-value", text)
            self.assertNotIn("abcdefghijkl", text)

    def test_daily_packet_reports_scores_notes_and_ci_failures_and_is_idempotent(self):
        self.manifest("failed", "2026-12-02T06:00:00", errors=[{"error": "alignment words unmatched"}])
        self.manifest("passed", "2026-12-02T07:00:00", status="delivered", gates=[])
        self.manifest("old", "2026-12-01T07:00:00")
        folder = self.root / "feedback"
        folder.mkdir()
        for rid, at in (("current", "2026-12-01T22:00:00+00:00"), ("old", "2026-12-01T00:00:00+00:00")):
            (folder / f"{rid}.json").write_text(json.dumps({
                "at": at, "workflow_run_id": rid, "status": "failure", "url": "https://github.com/run",
                "log_excerpt": "AssertionError: cache is stale",
            }))
        output = str(self.root / "daily")
        args = argparse.Namespace(state=str(self.root), date="2026-12-02", output=output)
        feedback.daily(args)
        first = Path(output + ".json").read_text()
        feedback.daily(args)
        self.assertEqual(first, Path(output + ".json").read_text())
        packet = json.loads(first)
        self.assertEqual([r["run_id"] for r in packet["runs"]], ["failed", "passed"])
        self.assertEqual([r["workflow_run_id"] for r in packet["pipeline_failures"]], ["current"])
        report = Path(output + ".md").read_text()
        for value in ("6.68", "7", "script.critic_score", "Name it first", "alignment words unmatched", "AssertionError"):
            self.assertIn(value, report)
        self.assertIn("Reports-only mode", Path(output + "-instructions.md").read_text())

    def test_invalid_manifest_is_an_explicit_failure_not_an_empty_success_report(self):
        self.manifest("broken", "2026-12-02T06:00:00")
        (self.root / "runs" / "broken" / "run.json").write_text("{")
        with self.assertRaises(json.JSONDecodeError):
            feedback.collect(self.root)
