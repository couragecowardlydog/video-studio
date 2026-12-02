"""`check`: one free read per integration before a scheduled run spends anything."""
import unittest
from unittest import mock

KEYS = {"OPENAI_API_KEY": "sk-OPENAI-SECRET", "TAVILY_API_KEY": "tvly-SECRET", "PEXELS_API_KEY": "PEXELS-SECRET",
        "FREESOUND_API_KEY": "FREESOUND-SECRET", "META_PAGE_ID": "1234", "META_PAGE_TOKEN": "EAA-META-SECRET"}


class ConnectionsTest(unittest.TestCase):
    def check(self, env=KEYS, failing=(), publish=True):
        from shorts.studio import connections
        calls = []

        def get(url, headers=None):
            calls.append(url)
            if any(f in url for f in failing):
                raise OSError(f"HTTP 401 for {url} {headers}")      # a careless error echoes the secret
            return {"name": "My Page"} if "facebook" in url else {}
        with mock.patch.dict("os.environ", env, clear=True), mock.patch.object(connections, "_get", get), \
                mock.patch.object(connections, "_local", return_value=[]):
            return connections.check(publish=publish), calls

    def by_name(self, results):
        return {r["name"]: r for r in results}

    def test_every_integration_answers_and_the_run_may_go(self):
        results, calls = self.check()
        from shorts.studio import connections
        self.assertTrue(connections.ready(results))
        self.assertEqual(set(self.by_name(results)), {"openai", "tavily", "pexels", "freesound", "facebook"})
        self.assertEqual(self.by_name(results)["facebook"]["detail"], "My Page")
        self.assertEqual(len(calls), 5)

    def test_a_rejected_required_key_stops_the_run(self):
        from shorts.studio import connections
        results, _ = self.check(failing=("openai",))
        self.assertFalse(connections.ready(results))
        self.assertIn("401", self.by_name(results)["openai"]["detail"])

    def test_a_missing_key_fails_without_a_call(self):
        from shorts.studio import connections
        env = {k: v for k, v in KEYS.items() if k != "PEXELS_API_KEY"}
        results, calls = self.check(env=env)
        self.assertFalse(connections.ready(results))
        self.assertFalse(any("pexels" in c for c in calls))

    def test_optional_integrations_only_warn(self):
        from shorts.studio import connections
        results, _ = self.check(failing=("tavily", "freesound"))
        self.assertTrue(connections.ready(results))
        self.assertFalse(self.by_name(results)["freesound"]["ok"])

    def test_facebook_is_not_needed_when_nothing_is_posted(self):
        from shorts.studio import connections
        env = {k: v for k, v in KEYS.items() if not k.startswith("META")}
        results, _ = self.check(env=env, publish=False)
        self.assertTrue(connections.ready(results))
        self.assertNotIn("facebook", self.by_name(results))

    def test_no_secret_ever_appears_in_a_result(self):
        results, _ = self.check(failing=("openai", "pexels", "freesound", "facebook"))
        self.assertFalse([k for k, v in KEYS.items() if "SECRET" in v and v in str(results)])


class FreeStackConnectionsTest(unittest.TestCase):
    """With ai.free.json the run depends on the local model server and the search container instead of Tavily."""

    def setUp(self):
        from shorts import ai
        ai.configure({"providers": {"ollama": {"base_url": "http://ollama.test"}, "searxng": {"base_url": "http://searx.test"}},
                      "roles": {"fast": {"provider": "ollama", "model": "qwen3:4b"},
                                "embed": {"provider": "ollama", "model": "nomic-embed-text"},
                                "search": {"provider": "searxng", "model": "basic"},
                                "search_hosted": {"provider": "searxng", "model": "basic"},
                                "speech": {"provider": "kokoro", "model": "kokoro-v1.0"}}})
        self.addCleanup(ai.configure)

    def check(self, models):
        from shorts.studio import connections

        def get(url, headers=None):
            return {"models": [{"name": m} for m in models]} if "ollama" in url else {"results": [{"url": "u"}]}
        with mock.patch.dict("os.environ", KEYS, clear=True), mock.patch.object(connections, "_get", get), \
                mock.patch.object(connections, "_local", return_value=[]), \
                mock.patch.object(connections, "_importable", return_value=True), \
                mock.patch("shorts.ai.kokoro.KokoroProvider._engine", return_value=object()):
            return {r["name"]: r for r in connections.check(publish=False)}

    def test_local_services_are_checked_and_tavily_is_not(self):
        from shorts.studio import connections
        results = self.check(["qwen3:4b", "nomic-embed-text:latest"])
        self.assertTrue({"ollama", "searxng", "kokoro"} <= set(results))
        self.assertNotIn("tavily", results)
        self.assertTrue(connections.ready(results.values()))

    def test_a_model_that_is_not_pulled_stops_the_run(self):
        from shorts.studio import connections
        results = self.check(["qwen3:4b"])
        self.assertFalse(connections.ready(results.values()))
        self.assertIn("nomic-embed-text", results["ollama"]["detail"])


if __name__ == "__main__":
    unittest.main()
