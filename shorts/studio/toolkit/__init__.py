"""The toolkit: reusable tools the engineer builds when a story needs one (a weather API, a unit converter,
a data source), callable by the executive producer and by specialists.

A tool is one module in this package defining:
    TOOL = {"name": str, "description": str, "parameters": <strict JSON schema object>}
    def run(args: dict) -> dict       # JSON-serialisable; network tools must be testable from a fixture
Strict means every property is required and additionalProperties is false (what agent runtimes accept).
Modules are discovered on import and again by reload() after the engineer adds one mid-run; a module
that does not meet the contract is skipped and listed in ERRORS, never half-registered.
"""
import importlib
import json
import pkgutil

TOOLS, ERRORS = {}, {}
RESULT_CHARS = 8000


def contract_problems(mod):
    tool = getattr(mod, "TOOL", None)
    if not isinstance(tool, dict) or not callable(getattr(mod, "run", None)):
        return "needs TOOL = {name, description, parameters} and run(args)"
    p = tool.get("parameters") or {}
    if not str(tool.get("name", "")).isidentifier() or len(tool.get("description", "")) < 20:
        return "TOOL.name must be an identifier and TOOL.description at least 20 characters"
    if (p.get("type") != "object" or p.get("additionalProperties") is not False
            or sorted(p.get("required", [])) != sorted(p.get("properties", {}))):
        return "TOOL.parameters must be a strict object schema (all properties required, additionalProperties false)"
    return ""


def reload():
    """Import tool modules added since startup. Returns the new tool names."""
    before = set(TOOLS)
    importlib.invalidate_caches()
    for info in pkgutil.iter_modules(__path__):
        try:
            mod = importlib.import_module(f"{__name__}.{info.name}")
        except Exception as e:
            ERRORS[info.name] = f"import failed: {e}"
            continue
        problem = contract_problems(mod)
        if problem:
            ERRORS[info.name] = problem
            continue
        TOOLS[mod.TOOL["name"]] = mod
        ERRORS.pop(info.name, None)
    return sorted(set(TOOLS) - before)


def names():
    return sorted(TOOLS)


def catalog():
    return [{"name": n, "description": m.TOOL["description"],
             "parameters": list(m.TOOL["parameters"]["properties"])} for n, m in sorted(TOOLS.items())]


def call(name, args):
    if name not in TOOLS:
        return {"error": f"no tool {name!r}; available: {names()}"}
    try:
        out = TOOLS[name].run(dict(args))
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}
    text = json.dumps(out, ensure_ascii=False, default=str)
    return out if len(text) <= RESULT_CHARS else {"truncated": True, "result": text[:RESULT_CHARS]}


def agent_tools(wanted=None):
    from ..ports import AgentTool
    return [AgentTool(n, m.TOOL["description"], m.TOOL["parameters"], lambda args, n=n: call(n, args))
            for n, m in sorted(TOOLS.items()) if wanted is None or n in wanted]


reload()
