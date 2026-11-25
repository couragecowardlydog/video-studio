"""The creative crew. Each member is an AgentSpec run through the configured AgentRuntime.

Members never call a vendor directly: they build a prompt, ask the runtime for schema-valid JSON,
then deterministic code validates/repairs the output so the renderer contract always holds.
"""
import json

from ... import ai
from .. import plugins
from ..ports import AgentSpec

S = {"type": "string"}
B = {"type": "boolean"}
N = {"type": "number"}
I = {"type": "integer"}


def obj(**props):
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def arr(items):
    return {"type": "array", "items": items}


def enum(values):
    return {"type": "string", "enum": list(values)}


class Member:
    key = "member"
    title = "Crew member"
    schema_name = "result"

    def schema(self, **ctx):
        raise NotImplementedError

    def instructions(self, **ctx):
        raise NotImplementedError

    def ask(self, tracer, prompt, attempts=2, **ctx):
        """Run one agent turn inside a traced span; retry once on a provider/format error."""
        role = plugins.config()["crew_roles"].get(self.key, "fast")
        spec = AgentSpec(name=self.title, role=role, instructions=self.instructions(**ctx),
                         schema=self.schema(**ctx), schema_name=self.schema_name)
        runtime = plugins.get("runtime")
        last = None
        for attempt in range(attempts):
            with tracer.span(f"agent.{self.key}", role=role, attempt=attempt + 1, runtime=runtime.name) as span:
                try:
                    result = runtime.run(spec, prompt)
                    span.set(output_chars=len(json.dumps(result.data)))
                    return result.data
                except ai.BudgetExceeded:
                    raise
                except ai.AIError as e:
                    last = e
                    span.status, span.error = "retry", str(e)
        raise last
