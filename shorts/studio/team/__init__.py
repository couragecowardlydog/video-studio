"""The creative crew. Each member is an AgentSpec run through the configured AgentRuntime.

Members never call a vendor directly: they build a prompt, ask the runtime for schema-valid JSON,
then deterministic code validates/repairs the output so the renderer contract always holds.
"""
import datetime
import json

from ... import ai
from .. import plugins
from ..ports import AgentSpec

S = {"type": "string"}
B = {"type": "boolean"}
N = {"type": "number"}
I = {"type": "integer"}


def dated(instructions, today=None):
    """Prefix the real date: models' training ends before today, so without it they read today's
    researched reporting as an unverifiable "future-dated" claim and hedge or put the story on hold."""
    today = today or datetime.date.today()
    return (f"Today is {today:%A, %B} {today.day}, {today.year}. Headlines and research notes come from live searches "
            "made today: treat events dated up to today as current reporting, judged only on their cited sources, "
            "not as future or unverifiable because they are newer than your training.\n\n" + instructions)


def obj(**props):
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def arr(items):
    return {"type": "array", "items": items}


def enum(values):
    return {"type": "string", "enum": list(values)}


BRIEFED = ("showrunner", "story_editor", "writer")


def _audience_section(key):
    """The page's audience brief for the agents that decide what to make and how it opens."""
    if key not in BRIEFED:
        return ""
    from .. import audience
    try:
        return audience.brief_section()
    except Exception:  # noqa: BLE001 - a missing or broken brief never stops a run
        return ""


def configured_tools(key, role, runtime):
    """The read-only toolkit tools config agent_tools gives this agent, each call counted against one turn's cap.
    None when tools are off (lean runs), the agent has none, or the runtime cannot call tools for this role."""
    from ..ports import AgentTool
    cfg = plugins.config()["agent_tools"]
    wanted = cfg["agents"].get(key) or []
    if not cfg["enabled"] or not wanted or not runtime.can_use_tools(role):
        return []
    from .. import toolkit
    left = [cfg["calls_per_turn"]]

    def capped(tool):
        def invoke(args):
            if left[0] <= 0:
                return {"error": "tool budget for this turn is used up: answer with what you have"}
            left[0] -= 1
            return tool.invoke(args)
        return AgentTool(tool.name, tool.description, tool.parameters, invoke)
    return [capped(t) for t in toolkit.agent_tools(wanted)]


class Member:
    key = "member"
    title = "Crew member"
    schema_name = "result"

    def schema(self, **ctx):
        raise NotImplementedError

    def instructions(self, **ctx):
        raise NotImplementedError

    def tools(self):
        return []

    def max_turns(self):
        """Model turns allowed per run; None = the runtime default (enough for one schema answer)."""
        return None

    def ask(self, tracer, prompt, attempts=2, **ctx):
        """Run one agent turn inside a traced span; retry once on a provider/format error."""
        from .. import craft
        role = getattr(self, "role", None) or plugins.config()["crew_roles"].get(self.key, "fast")
        runtime = plugins.get("runtime")
        instructions = self.instructions(**ctx) + craft.section(self.key) + _audience_section(self.key)
        tools, max_turns = self.tools(), self.max_turns()
        extra = [t for t in configured_tools(self.key, role, runtime) if t.name not in {x.name for x in tools}]
        if extra:
            tools = tools + extra
            max_turns = (max_turns or 3) + plugins.config()["agent_tools"]["calls_per_turn"]
        spec = AgentSpec(name=self.title, role=role, instructions=dated(instructions),
                         schema=self.schema(**ctx), schema_name=self.schema_name, tools=tools,
                         max_turns=max_turns)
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
