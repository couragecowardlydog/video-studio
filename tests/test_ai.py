import datetime
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from shorts import ai, narration
from shorts.ai import registry
from shorts.ai.openai import OpenAIProvider


class FakeProvider(ai.Provider):
    name = "fake"
    calls = []

    def generate(self, model, prompt, **kwargs):
        FakeProvider.calls.append(("generate", model, prompt, kwargs))
        return ai.TextResult(text='{"ok": true}', data={"ok": True},
                             usage=ai.Usage(input_tokens=1000, output_tokens=100))

    def speak(self, model, text, **kwargs):
        FakeProvider.calls.append(("speak", model, text, kwargs))
        return ai.SpeechResult(audio=b"RIFF-fake", format="wav", usage=ai.Usage(characters=len(text)))

    def search(self, model, query, **kwargs):
        FakeProvider.calls.append(("search", model, query, kwargs))
        return ai.SearchResult(answer="a", sources=[ai.Source("https://x.test")], queries=[query],
                               usage=ai.Usage(search_calls=1))


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        ai.register_provider("fake", FakeProvider)
        FakeProvider.calls = []
        self.config = {
            "ledger": os.path.join(self.tmp.name, "usage.jsonl"),
            "search_cache": os.path.join(self.tmp.name, "search"),
            "roles": {"fast": {"provider": "fake", "model": "f-1", "reasoning": "low"},
                      "speech": {"provider": "fake", "model": "voice-1"},
                      "search": {"provider": "fake", "model": "s-1", "max_calls_per_run": 1, "cache_hours": 1}},
            "prices": {"fake:f-1": {"input": 1.0, "output": 10.0}, "fake:web_search": {"search_call": 0.01}},
        }
        ai.configure(self.config)

    def tearDown(self):
        ai.configure({})
        self.tmp.cleanup()

    def test_role_routes_to_configured_provider_and_meters_cost(self):
        result = ai.text("fast").generate("hi", schema={"type": "object"})
        self.assertEqual(result.data, {"ok": True})
        self.assertEqual(FakeProvider.calls[0][1], "f-1")
        self.assertEqual(FakeProvider.calls[0][3]["reasoning"], "low")
        with open(self.config["ledger"]) as f:
            row = json.loads(f.read())
        self.assertEqual((row["provider"], row["role"]), ("fake", "fast"))
        self.assertAlmostEqual(row["est_cost_usd"], 0.002)

    def test_env_override_switches_model_without_editing_config(self):
        with patch.dict(os.environ, {"AI_ROLE_FAST": "fake:f-2"}):
            ai.configure(self.config)
        ai.text("fast").generate("hi")
        self.assertEqual(FakeProvider.calls[0][1], "f-2")

    def test_daily_budget_blocks_call_before_provider_is_hit(self):
        today = datetime.datetime.now().isoformat()
        with open(self.config["ledger"], "w") as f:
            f.write(json.dumps({"ts": today, "est_cost_usd": 2.5}) + "\n")
        with self.assertRaises(ai.BudgetExceeded):
            ai.text("fast").generate("hi")
        self.assertEqual(FakeProvider.calls, [])

    def test_search_is_cached_and_capped_per_run(self):
        first = ai.web_search().search("q1")
        again = ai.web_search().search("q1")
        self.assertEqual([s.url for s in again.sources], [s.url for s in first.sources])
        self.assertEqual(len(FakeProvider.calls), 1)
        with self.assertRaises(ai.BudgetExceeded):
            ai.web_search().search("q2")

    def test_unknown_provider_is_reported(self):
        ai.configure({**self.config, "roles": {"fast": {"provider": "nope", "model": "x"}}})
        with self.assertRaises(ai.AIError):
            ai.text("fast")

    def test_narration_uses_speech_role_with_provider_specific_cache(self):
        path = narration.synthesize(["Hello there."], {"voice": "v"}, self.tmp.name)
        with open(path, "rb") as f:
            self.assertEqual(f.read(), b"RIFF-fake")
        self.assertEqual(FakeProvider.calls[0][:3], ("speak", "voice-1", "Hello there."))
        narration.synthesize(["Hello there."], {"voice": "v"}, self.tmp.name)
        self.assertEqual(len(FakeProvider.calls), 1)
        with self.assertRaises(SystemExit):
            narration.synthesize(["Hi"], {"provider": "openai"}, self.tmp.name)

    def test_narration_directs_each_line(self):
        deliveries = [{"emotion": "quiet disbelief", "pace": "slow", "stress": ["salt"], "note": "hold before it"},
                      None]
        narration.synthesize(["It is made of salt.", "Tell me below."], {"voice": "v", "instructions": "Warm."},
                             self.tmp.name, deliveries)
        instructions = FakeProvider.calls[0][3]["instructions"]
        self.assertIn("Warm.", instructions)
        self.assertIn('1. "It is made of salt...." - quiet disbelief; slow pace; stress "salt"; hold before it',
                      instructions)
        self.assertNotIn("2. ", instructions.split("Line-by-line direction")[1])


class OpenAIParsingTest(unittest.TestCase):
    def setUp(self):
        self.provider = OpenAIProvider({})

    def test_search_collects_unique_citations_and_counts_calls(self):
        response = {"output": [
            {"type": "web_search_call", "action": {"type": "search", "query": "sandisk"}},
            {"type": "web_search_call", "action": {"type": "open_page"}},
            {"type": "message", "content": [{"type": "output_text", "text": "Answer", "annotations": [
                {"type": "url_citation", "url": "https://a.test/x?id=7&utm_source=openai", "title": "A"},
                {"type": "url_citation", "url": "https://a.test/x?id=7", "title": "A"},
                {"type": "url_citation", "url": "https://b.test", "title": "B"}]}]}],
            "usage": {"input_tokens": 9000, "output_tokens": 50, "input_tokens_details": {"cached_tokens": 1000}}}
        with patch.object(self.provider, "_post", return_value=response) as post:
            result = self.provider.search("gpt-5-mini", "sandisk", allowed_domains=["reuters.com"])
        tool = post.call_args[0][1]["tools"][0]
        self.assertEqual(tool["filters"], {"allowed_domains": ["reuters.com"]})
        self.assertEqual([s.url for s in result.sources], ["https://a.test/x?id=7", "https://b.test"])
        self.assertEqual((result.queries, result.usage.search_calls), (["sandisk"], 1))
        self.assertEqual(result.usage.cached_input_tokens, 1000)

    def test_truncated_or_refused_output_raises(self):
        for response in ({"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}},
                         {"output": [{"type": "message", "content": [{"type": "refusal", "refusal": "no"}]}]}):
            with patch.object(self.provider, "_post", return_value=response), self.assertRaises(ai.AIError):
                self.provider.generate("gpt-5-mini", "x")

    def test_schema_output_is_parsed_and_invalid_json_rejected(self):
        ok = {"output": [{"type": "message", "content": [{"type": "output_text", "text": '{"a": 1}'}]}]}
        with patch.object(self.provider, "_post", return_value=ok) as post:
            self.assertEqual(self.provider.generate("m", "x", schema={"type": "object"}).data, {"a": 1})
        self.assertTrue(post.call_args[0][1]["text"]["format"]["strict"])
        bad = {"output": [{"type": "message", "content": [{"type": "output_text", "text": "{oops"}]}]}
        with patch.object(self.provider, "_post", return_value=bad), self.assertRaises(ai.AIError):
            self.provider.generate("m", "x", schema={"type": "object"})

    def test_images_are_sent_as_input_images_with_the_prompt(self):
        ok = {"output": [{"type": "message", "content": [{"type": "output_text", "text": "fine"}]}]}
        with patch.object(self.provider, "_post", return_value=ok) as post:
            self.provider.generate("m", "rate these", images=[b"\xff\xd8jpeg"], image_detail="high")
        text, image = post.call_args[0][1]["input"][0]["content"]
        self.assertEqual(text, {"type": "input_text", "text": "rate these"})
        self.assertEqual(image["detail"], "high")
        self.assertTrue(image["image_url"].startswith("data:image/jpeg;base64,"))

    def test_conversational_speech_retakes_a_paraphrase_and_bills_audio_tokens(self):
        script = "Three hundred million people watched. Tell me below."
        pcm = b"\x00\x01" * 24000
        takes = [(pcm, "Sure! Here is the narration you asked for.", ai.Usage(input_tokens=50, audio_output_tokens=100)),
                 (pcm, script, ai.Usage(input_tokens=50, output_tokens=12, audio_output_tokens=120))]
        with patch.object(self.provider, "_realtime_take", side_effect=takes) as take:
            result = self.provider.speak("gpt-realtime-2.1-mini", script, voice="marin")
        self.assertEqual(take.call_count, 2)
        self.assertEqual(result.transcript, script)
        self.assertTrue(result.audio.startswith(b"RIFF"))
        self.assertAlmostEqual(result.usage.audio_seconds, 1.0)
        self.assertEqual((result.usage.audio_output_tokens, result.usage.input_tokens), (220, 100))
        ai.configure({})
        cost = registry.estimate_cost("openai", "gpt-realtime-2.1-mini", result.usage)
        self.assertAlmostEqual(cost, (100 * 0.6 + 12 * 2.4 + 220 * 20.0 + len(script) / 4 * 0) / 1e6)


class CacheWriteCostTest(unittest.TestCase):
    def tearDown(self):
        ai.configure({})

    def test_cache_writes_bill_at_their_ttl_rate_instead_of_plain_input(self):
        ai.configure({"prices": {"x:m": {"input": 2.0, "cached_input": 0.1, "output": 10.0}}})
        usage = ai.Usage(input_tokens=10000, cached_input_tokens=2000, cache_write_30m_tokens=3000,
                         cache_write_12h_tokens=1000, output_tokens=100)
        expected = (4000 * 2.0 + 2000 * 0.1 + 3000 * 2.0 * 1.25 + 1000 * 2.0 * 2.5 + 100 * 10.0) / 1e6
        self.assertAlmostEqual(registry.estimate_cost("x", "m", usage), expected)

    def test_provider_reads_cache_writes_by_ttl(self):
        usage = OpenAIProvider._usage({"usage": {"input_tokens": 3000, "output_tokens": 5, "input_tokens_details": {
            "cached_tokens": 100, "cache_write_tokens": 2900,
            "cache_write_tokens_details": {"ttl_12h_tokens": 1700, "ttl_30m_tokens": 1200}}}})
        self.assertEqual((usage.cached_input_tokens, usage.cache_write_12h_tokens, usage.cache_write_30m_tokens),
                         (100, 1700, 1200))


if __name__ == "__main__":
    unittest.main()
