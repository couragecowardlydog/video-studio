"""Runs agents through the zero-dependency `shorts.ai` role registry (any registered provider)."""
from ... import ai
from ..ports import AgentResult, AgentRuntime


class RegistryRuntime(AgentRuntime):
    name = "registry"

    def run(self, spec, prompt):
        if spec.tools:
            raise ai.Unsupported("Function tools require the openai_agents runtime; registry does not execute tools")
        result = ai.text(spec.role).generate(prompt, system=spec.instructions, schema=spec.schema,
                                             schema_name=spec.schema_name)
        return AgentResult(data=result.data, text=result.text)
