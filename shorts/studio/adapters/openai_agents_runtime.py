"""OpenAI Agents SDK runtime + trace exporter.

Agents run through `agents.Runner` with strict JSON-schema outputs, so every crew turn shows up in
the OpenAI Traces dashboard (platform.openai.com/traces) with its generation span, nested under the
studio's own stage spans. Usage is still metered into the shorts.ai ledger, so budgets and unit
economics stay vendor-neutral. Roles whose provider is not OpenAI fall back to the registry runtime.
"""
import asyncio
import concurrent.futures
import contextvars
import json
import threading

from ... import ai
from ..ports import AgentResult, AgentRuntime
from .registry_runtime import RegistryRuntime


def _sdk():
    import agents  # optional dependency: pip install openai-agents
    return agents


class _Loop:
    """One long-lived event loop for every agent run in the process.

    The SDK's shared OpenAI client binds asyncio primitives to the first loop that uses it, so runs
    on per-thread loops (parallel research desks, a researcher dispatched from inside another agent's
    tool call) fail with "bound to a different event loop". Every run is submitted here instead: parallel
    callers interleave on this loop, and a nested run started from a tool (tools execute in worker
    threads) runs on it while the outer run awaits that tool."""
    _loop, _thread, _lock = None, None, threading.Lock()

    @classmethod
    def run(cls, coro):
        with cls._lock:
            if cls._loop is None or cls._loop.is_closed():
                cls._loop = asyncio.new_event_loop()
                cls._thread = threading.Thread(target=cls._loop.run_forever, name="agents-loop", daemon=True)
                cls._thread.start()
        if threading.current_thread() is cls._thread:
            coro.close()
            raise ai.AIError("agent runs cannot block the agents loop; call tools through worker threads")
        # Run in the caller's context so its studio span / run id (ledger attribution) and SDK trace
        # carry into the agent run and its tool calls.
        context, done = contextvars.copy_context(), concurrent.futures.Future()

        def finish(task):
            if task.cancelled():
                done.cancel()
            elif task.exception() is not None:
                done.set_exception(task.exception())
            else:
                done.set_result(task.result())

        cls._loop.call_soon_threadsafe(lambda: cls._loop.create_task(coro, context=context).add_done_callback(finish))
        return done.result()


def _function_tool(sdk, tool):
    async def invoke(context, arguments):
        return json.dumps(await asyncio.to_thread(tool.invoke, json.loads(arguments)))

    return sdk.FunctionTool(name=tool.name, description=tool.description,
                            params_json_schema=tool.parameters, on_invoke_tool=invoke)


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

    def can_use_tools(self, role):
        return ai.role_settings(role)["provider"] == "openai"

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
                          model_settings=model_settings, output_type=output,
                          tools=[_function_tool(sdk, tool) for tool in spec.tools])
        try:
            result = _Loop.run(sdk.Runner.run(agent, prompt, max_turns=spec.max_turns or self.options.get("max_turns", 3)))
        except Exception as e:
            # a failed run still consumed tokens: meter what the SDK saw before it gave up
            details = getattr(e, "run_data", None)
            if details is not None:
                ai.record_usage(spec.role, "openai", settings["model"], "agent_run_failed", _usage(details.context_wrapper.usage))
            raise ai.AIError(f"{spec.name}: agent run failed: {e}") from e
        cost = ai.record_usage(spec.role, "openai", settings["model"], "agent_run", _usage(result.context_wrapper.usage))
        data = result.final_output
        return AgentResult(data=data, text=json.dumps(data), cost_usd=cost)


def _usage(u):
    cached = getattr(u.input_tokens_details, "cached_tokens", 0) or 0
    return ai.Usage(input_tokens=u.input_tokens, cached_input_tokens=cached, output_tokens=u.output_tokens,
                    requests=u.requests)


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
