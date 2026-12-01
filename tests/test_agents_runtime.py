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


if __name__ == "__main__":
    unittest.main()
