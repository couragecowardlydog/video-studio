import types
import unittest

from shorts.studio.adapters import openai_agents_runtime as rt
from shorts.studio.ports import AgentSpec


def spec(tools=()):
    return AgentSpec(name="Critic", role="judge", instructions="Judge the script.", schema={}, schema_name="x",
                     tools=list(tools))


class PromptCacheTest(unittest.TestCase):
    """GPT-6.2 bills top-level instructions uncached on every call, so the static role brief goes in a developer
    message with a long-lived breakpoint; the unique prompt is only written to cache when a tool loop re-reads it."""

    def test_instructions_move_into_a_cached_developer_message(self):
        instructions, items, cache = rt._cacheable(spec(), "Script v1", {"instructions_ttl": "12h"})
        self.assertIsNone(instructions)
        self.assertEqual(items[0]["role"], "developer")
        self.assertEqual(items[0]["content"][0]["text"], "Judge the script.")
        self.assertEqual(items[0]["content"][0]["prompt_cache_breakpoint"], {"mode": "explicit", "ttl": "12h"})
        self.assertEqual(items[1], {"role": "user", "content": [{"type": "input_text", "text": "Script v1"}]})
        self.assertEqual(cache["prompt_cache_options"], {"mode": "explicit"})
        # a stable per-agent key: the SDK otherwise generates one per run, so no run could reuse another's brief
        self.assertEqual(cache["extra_args"], {"prompt_cache_key": "studio:Critic"})

    def test_tool_loops_keep_implicit_caching_so_later_turns_reread_the_conversation(self):
        _, _, cache = rt._cacheable(spec(tools=["search"]), "Find it", {"instructions_ttl": "12h"})
        self.assertEqual(cache["prompt_cache_options"], {"mode": "implicit"})

    def test_disabled_keeps_plain_instructions(self):
        self.assertEqual(rt._cacheable(spec(), "Script v1", {}), ("Judge the script.", "Script v1", {}))

    def test_usage_bills_cache_writes_from_raw_responses(self):
        u = types.SimpleNamespace(input_tokens=5000, output_tokens=40, requests=2,
                                  input_tokens_details=types.SimpleNamespace(cached_tokens=1700))
        raws = [types.SimpleNamespace(raw_usage={"input_tokens_details": {"cache_write_tokens_details": {
                    "ttl_12h_tokens": 1700, "ttl_30m_tokens": 800}}}),
                types.SimpleNamespace(raw_usage=None)]
        usage = rt._usage(u, raws)
        self.assertEqual((usage.cached_input_tokens, usage.cache_write_12h_tokens, usage.cache_write_30m_tokens),
                         (1700, 1700, 800))


class LocalModelTest(unittest.TestCase):
    """Roles on a local Ollama model still run as SDK agents (so researchers keep their tools), over the
    OpenAI-compatible chat endpoint, without OpenAI-only prompt-cache or reasoning settings."""

    def setUp(self):
        from shorts import ai
        ai.configure({"providers": {"ollama": {"base_url": "http://runner:11434"}},
                      "roles": {"judge": {"provider": "ollama", "model": "qwen3:4b"}}})
        self.addCleanup(ai.configure)

    def test_ollama_roles_can_use_tools(self):
        self.assertTrue(rt.OpenAIAgentsRuntime().can_use_tools("judge"))

    def test_ollama_model_uses_the_chat_endpoint_on_the_local_server(self):
        from shorts import ai
        model, extra = rt._model(ai.role_settings("judge"))
        self.assertEqual(type(model).__name__, "OpenAIChatCompletionsModel")
        self.assertEqual(str(model._client.base_url), "http://runner:11434/v1/")
        self.assertNotIn("prompt_cache_options", extra)

    def test_a_crashed_local_model_runner_is_retried_not_fatal(self):
        # Ollama answers 500 when its runner dies (e.g. memory) and reloads it on the next request
        from shorts import ai
        rt._clients.clear()
        self.addCleanup(rt._clients.clear)
        model, _ = rt._model(ai.role_settings("judge"))
        self.assertEqual(model._client.max_retries, 1)

    def test_final_answer_json_is_parsed_from_plain_or_fenced_text(self):
        schema = {"type": "object", "required": ["answer"], "properties": {"answer": {"type": "string"}}}
        self.assertEqual(rt._local_json(spec(), schema, 'Done.\n```json\n{"answer": "545,567"}\n```'),
                         {"answer": "545,567"})

    def test_reasoning_examples_are_not_mixed_with_the_final_answer(self):
        schema = {"type": "object", "required": ["answer"]}
        text = 'Consider {"answer": "example"}. </think>\n{"answer": "545,567"}'
        self.assertEqual(rt._local_json(spec(), schema, text), {"answer": "545,567"})

    def test_empty_answers_fail_instead_of_inventing_research(self):
        from shorts import ai
        schema = {"type": "object", "required": ["answer", "source"], "properties": {}}
        for text in ("", "Reasoning only.</think>\n"):
            with self.subTest(text=text), self.assertRaises(ai.AIError):
                rt._local_json(spec(), schema, text)

    def test_prose_notes_get_one_schema_constrained_finalization_without_researching_again(self):
        from unittest.mock import patch
        from shorts import ai
        schema = {"type": "object", "required": ["answer", "source"], "properties": {}}
        notes = "The observed figure is 545,567. Source: https://census.gov/test"
        data = {"answer": "545,567", "source": "https://census.gov/test"}
        with patch.object(ai, "text") as role:
            role.return_value.generate.return_value = ai.TextResult(text="", data=data)
            self.assertEqual(rt._local_json(spec(), schema, notes), data)
        role.return_value.generate.assert_called_once()
        args, kwargs = role.return_value.generate.call_args
        self.assertIn(notes, args[0])
        self.assertIn("Do not add facts", args[0])
        self.assertEqual(kwargs["schema"], schema)

    def test_failed_schema_finalization_is_not_accepted(self):
        from unittest.mock import patch
        from shorts import ai
        schema = {"type": "object", "required": ["answer", "source"]}
        with patch.object(ai, "text") as role:
            role.return_value.generate.return_value = ai.TextResult(text="", data={"answer": "missing source"})
            with self.assertRaises(ai.AIError):
                rt._local_json(spec(), schema, "Some notes with no source")


if __name__ == "__main__":
    unittest.main()
