"""OpenAI Agents SDK runtime + trace exporter.

Agents run through `agents.Runner` with strict JSON-schema outputs, so every crew turn shows up in
the OpenAI Traces dashboard (platform.openai.com/traces) with its generation span, nested under the
studio's own stage spans. Usage is still metered into the shorts.ai ledger, so budgets and unit
economics stay vendor-neutral. Roles whose provider is not OpenAI fall back to the registry runtime.
"""
import json

from ... import ai
from ..ports import AgentResult, AgentRuntime
from .registry_runtime import RegistryRuntime


def _sdk():
    import agents  # optional dependency: pip install openai-agents
    return agents


class _JsonSchemaOutput:
    """Adapts a plain strict JSON schema to the SDK's AgentOutputSchemaBase contract."""

    def __init__(self, schema, name):
        self._schema, self._name = schema, name

    def is_plain_text(self):
        return False

    def name(self):
        return self._name

    def json_schema(self):
        return self._schema

    def is_strict_json_schema(self):
        return True

    def validate_json(self, json_str):
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            raise ai.AIError(f"Agent returned invalid JSON: {e}") from None


class OpenAIAgentsRuntime(AgentRuntime):
    name = "openai_agents"

    def __init__(self, options=None):
        super().__init__(options)
        self.fallback = RegistryRuntime(options)

    def run(self, spec, prompt):
        settings = ai.role_settings(spec.role)
        if settings["provider"] != "openai":
            return self.fallback.run(spec, prompt)
        sdk = _sdk()
        ai.registry.check_budget()
        output = type("JsonSchemaOutput", (_JsonSchemaOutput, sdk.AgentOutputSchemaBase), {})(spec.schema,
                                                                                            spec.schema_name)
        model_settings = sdk.ModelSettings()
        if settings.get("reasoning"):
            from openai.types.shared import Reasoning
            model_settings = sdk.ModelSettings(reasoning=Reasoning(effort=settings["reasoning"]))
        agent = sdk.Agent(name=spec.name, instructions=spec.instructions, model=settings["model"],
                          model_settings=model_settings, output_type=output)
        try:
            result = sdk.Runner.run_sync(agent, prompt, max_turns=self.options.get("max_turns", 3))
        except Exception as e:
            raise ai.AIError(f"{spec.name}: agent run failed: {e}") from e
        u = result.context_wrapper.usage
        cached = getattr(u.input_tokens_details, "cached_tokens", 0) or 0
        cost = ai.record_usage(spec.role, "openai", settings["model"], "agent_run",
                               ai.Usage(input_tokens=u.input_tokens, cached_input_tokens=cached,
                                        output_tokens=u.output_tokens))
        data = result.final_output
        return AgentResult(data=data, text=json.dumps(data), cost_usd=cost)


class OpenAITraceExporter:
    """Mirrors studio spans into the OpenAI Traces dashboard (one trace per run, grouped by run id)."""

    def __init__(self, workflow_name="shorts-studio"):
        self.workflow_name = workflow_name
        self._trace, self._spans = None, {}

    def on_run_start(self, tracer):
        sdk = _sdk()
        meta = {k: str(v)[:500] for k, v in tracer.metadata.items()}
        self._trace = sdk.trace(self.workflow_name, group_id=tracer.run_id, metadata={"run_id": tracer.run_id, **meta})
        self._trace.start(mark_as_current=True)

    def on_span_start(self, span):
        sdk = _sdk()
        s = sdk.custom_span(span.name, data={k: v for k, v in span.attrs.items() if k != "traceback"})
        s.start(mark_as_current=True)
        self._spans[span.id] = s

    def on_span_end(self, span):
        s = self._spans.pop(span.id, None)
        if not s:
            return
        s.span_data.data.update({"cost_usd": round(span.cost_usd, 6), "ai_calls": span.calls,
                                 "status": span.status, **{k: v for k, v in span.attrs.items() if k != "traceback"}})
        if span.error:
            from agents.tracing import SpanError
            s.set_error(SpanError(message=span.error, data=None))
        s.finish(reset_current=True)

    def on_run_end(self, tracer):
        if self._trace:
            self._trace.finish(reset_current=True)
            _sdk().flush_traces()
