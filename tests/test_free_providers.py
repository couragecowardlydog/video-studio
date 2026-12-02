"""Zero-cost providers: a local Ollama model, a self-hosted SearXNG + trafilatura, and Kokoro TTS on CPU."""
import io
import json
import unittest
import wave
from unittest.mock import patch

from shorts import ai
from shorts.ai import registry


class OllamaProviderTest(unittest.TestCase):
    def setUp(self):
        from shorts.ai.ollama import OllamaProvider
        self.sent = []
        self.p = OllamaProvider({"num_ctx": 8192})
        self.reply = {"message": {"content": '{"ok": true}'}, "prompt_eval_count": 120, "eval_count": 9,
                      "done_reason": "stop"}
        self.p._post = lambda path, body: self.sent.append((path, body)) or self.reply

    def test_schema_output_is_parsed_and_metered_at_zero_cost(self):
        out = self.p.generate("qwen3:4b", "hi", system="be brief", schema={"type": "object"}, images=[b"\x89PNG"])
        path, body = self.sent[0]
        self.assertEqual((path, body["format"], body["think"], body["options"]["num_ctx"]),
                         ("/api/chat", {"type": "object"}, False, 8192))
        self.assertEqual([m["role"] for m in body["messages"]], ["system", "user"])
        self.assertEqual(len(body["messages"][1]["images"]), 1)
        self.assertEqual((out.data, out.usage.input_tokens, out.usage.output_tokens), ({"ok": True}, 120, 9))
        self.assertEqual(registry.estimate_cost("ollama", "qwen3:4b", out.usage), 0)

    def test_truncated_or_invalid_json_is_an_error(self):
        self.reply = {"message": {"content": '{"ok": '}, "done_reason": "length"}
        with self.assertRaises(ai.AIError):
            self.p.generate("qwen3:4b", "hi", schema={"type": "object"})

    def test_empty_answers_and_missing_embeddings_are_errors(self):
        self.reply = {"message": {"content": ""}}
        with self.assertRaises(ai.AIError):
            self.p.generate("qwen3:4b", "hi")
        self.reply = {"embeddings": []}
        with self.assertRaises(ai.AIError):
            self.p.embed("nomic-embed-text", ["a"])

    def test_embeddings(self):
        self.reply = {"embeddings": [[0.1, 0.2], [0.3, 0.4]], "prompt_eval_count": 4}
        out = self.p.embed("nomic-embed-text", ["a", "b"])
        self.assertEqual((out.vectors, self.sent[0][0]), ([[0.1, 0.2], [0.3, 0.4]], "/api/embed"))


class SearxngProviderTest(unittest.TestCase):
    def setUp(self):
        from shorts.ai.searxng import SearxngProvider
        self.p = SearxngProvider({"base_url": "http://searx.test", "max_results": 2})
        self.urls = []

    def test_search_maps_topic_time_and_domains_and_costs_nothing(self):
        results = {"results": [{"url": "https://bbc.com/a", "title": "A", "content": "passage", "publishedDate": "d"},
                               {"url": "https://spam.test/b", "title": "B"},
                               {"url": "https://www.youtube.com/watch?v=1", "title": "video"},
                               {"url": "https://bbc.com/c", "title": "C"},
                               {"url": "https://bbc.com/d", "title": "D"}]}
        self.p._get = lambda url: self.urls.append(url) or json.dumps(results).encode()
        out = self.p.search("basic", "flood", topic="news", time_range="week", blocked_domains=["spam.test"])
        self.assertIn("categories=news", self.urls[0])
        self.assertIn("time_range=week", self.urls[0])
        self.assertEqual([s.url for s in out.sources], ["https://bbc.com/a", "https://bbc.com/c"])
        self.assertEqual((out.sources[0].snippet, out.usage.search_calls, out.usage.credits), ("passage", 1, 0))

    def test_an_empty_news_search_falls_back_to_general_results(self):
        replies = iter([b'{"results": []}', b'{"results": [{"url": "https://ap.test/1"}]}'])
        self.p._get = lambda url: self.urls.append(url) or next(replies)
        out = self.p.search("basic", "flood", topic="news", time_range="week")
        self.assertIn("categories=general", self.urls[1])
        self.assertIn("time_range=week", self.urls[1])
        self.assertEqual([s.url for s in out.sources], ["https://ap.test/1"])

    def test_allowed_domains_become_site_filters(self):
        self.p._get = lambda url: self.urls.append(url) or b'{"results": [{"url": "https://x.test/1"}]}'
        out = self.p.search("basic", "flood", allowed_domains=["nws.gov"])
        self.assertIn("site%3Anws.gov", self.urls[0])
        self.assertEqual(out.sources, [])                                   # off-domain results are dropped

    def test_extract_reads_articles_and_reports_blocked_or_short_pages(self):
        pages = {"https://ok.test": "word " * 200, "https://wall.test": "Just a moment... verify you are human",
                 "https://tiny.test": "too short"}
        with patch.object(self.p, "_get", lambda url: pages[url].encode()), \
                patch("shorts.ai.searxng._text", lambda body, url: body.decode()):
            out = self.p.extract("basic", list(pages))
        self.assertEqual([p.url for p in out.pages], ["https://ok.test"])
        self.assertEqual(sorted(out.failed), ["https://tiny.test", "https://wall.test"])
        self.assertEqual(out.usage.credits, 0)

    def test_wikimedia_pages_are_fetched_with_an_identifying_user_agent(self):
        from shorts.ai import searxng
        sent = []

        class Reply(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

        def urlopen(req, timeout):
            sent.append((req.full_url, req.get_header("User-agent")))
            return Reply(b"ok")

        with patch.object(searxng.urllib.request, "urlopen", urlopen):
            self.p._get("https://en.wikipedia.org/wiki/Earthquake")
            self.p._get("https://bbc.com/a")
        self.assertEqual(sent[0][1], searxng.BOT_USER_AGENT)        # Wikimedia's robot policy: identify the client
        self.assertIn("github.com", searxng.BOT_USER_AGENT)
        self.assertEqual(sent[1][1], searxng.USER_AGENT)


class KokoroProviderTest(unittest.TestCase):
    def test_speak_returns_wav_and_maps_speed(self):
        import numpy as np
        from shorts.ai.kokoro import KokoroProvider
        calls = []

        class Engine:
            def create(self, text, voice, speed, lang):
                calls.append((text, voice, speed, lang))
                return np.zeros(24000, dtype="float32"), 24000

        p = KokoroProvider({"voice": "am_michael"})
        p._engine = lambda: Engine()
        out = p.speak("kokoro-v1.0", "Hello there.", voice="cedar", speed=1.1)
        self.assertEqual(calls[0][1:], ("am_michael", 1.1, "en-us"))        # OpenAI voice names map to the default
        with wave.open(io.BytesIO(out.audio)) as w:
            self.assertEqual((w.getframerate(), w.getnframes()), (24000, 24000))
        self.assertEqual((out.format, out.usage.audio_seconds), ("wav", 1.0))

    def test_a_kokoro_voice_name_is_used_as_given(self):
        from shorts.ai.kokoro import KokoroProvider
        self.assertEqual(KokoroProvider({}).voice_for("bf_emma"), "bf_emma")


class FreeConfigTest(unittest.TestCase):
    def test_free_studio_maps_each_hosts_voice_persona(self):
        from shorts.studio import hosts, plugins
        from shorts import ai
        try:
            with open(registry._path("ai.free.json")) as f:
                ai.configure(json.load(f))
            with open(registry._path("tools/free_stack/studio.free.json")) as f:
                plugins.configure(json.load(f))
            for archetype in hosts.PLAYBOOK_HOSTS:
                with self.subTest(archetype=archetype):
                    self.assertTrue(hosts.for_playbook(archetype)["voice_id"])
        finally:
            ai.configure()
            plugins.configure()

    def test_free_lean_runs_keep_full_research_and_revisions(self):
        """Lean's limits save paid tokens; local tokens are free, so the free profile restores full depth."""
        from shorts.studio import plugins
        try:
            with open(registry._path("tools/free_stack/studio.free.json")) as f:
                cfg = plugins.configure(json.load(f))
            with plugins.overlay(cfg["lean"]["overrides"]) as lean:
                full = plugins.DEFAULTS
                self.assertGreaterEqual(lean["max_revisions"], full["max_revisions"])
                self.assertGreaterEqual(lean["research_follow_ups"], full["research_follow_ups"])
                for key in ("searches_per_desk", "max_turns"):
                    self.assertGreaterEqual(lean["researcher"][key], full["researcher"][key], key)
                self.assertTrue(lean["researcher"]["fact_desk_dispatch"])
                self.assertEqual(lean["min_critic_score"], full["min_critic_score"])   # quality bar unchanged
            self.assertFalse(cfg["publish"]["enabled"])          # feasibility reels are reviewed, never posted
        finally:
            plugins.configure()
        with open(registry._path("ai.free.json")) as f:
            roles = json.load(f)["roles"]
        searches = lean["researcher"]["searches_per_desk"] * lean["researcher"]["parallel_desks"]
        self.assertGreater(roles["search"]["max_calls_per_run"], searches)      # follow-ups still have budget

    def test_free_config_uses_no_paid_provider(self):
        with open(registry._path("ai.free.json")) as f:
            config = registry._merge(registry.DEFAULTS, json.load(f))
        paid = {r: s for r, s in config["roles"].items()
                if s["provider"] in ("openai", "tavily") and r != "moderation"}
        self.assertEqual(paid, {})
        self.assertEqual(config["roles"]["moderation"]["model"], "omni-moderation-latest")   # free endpoint
        for role, settings in config["roles"].items():
            usage = ai.Usage(input_tokens=10**6, output_tokens=10**6, search_calls=100, credits=100, audio_seconds=600)
            if role == "moderation":
                usage = ai.Usage(input_tokens=10**6, requests=1)
            self.assertEqual(registry.estimate_cost(settings["provider"], settings["model"], usage), 0, role)


if __name__ == "__main__":
    unittest.main()
