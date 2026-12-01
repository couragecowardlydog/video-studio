"""Code evolution: an engineer agent turns a repair proposal into a reviewable, test-proven patch.

Bounded:
  - Fix edits are exact find/replace on files under `code_evolution.allowed_paths`, never on
    `protected_paths` (the delivery gates, this module, config and secrets cannot be weakened).
  - Test edits may only CREATE new files `tests/test_evolved_*.py`; existing tests are read-only,
    so the suite can only grow.
  - At most `max_files` files and `max_changed_lines` diff lines, `max_turns` agent turns and
    `max_cost_usd` per proposal.
Validated in a throwaway copy of the code with API keys stripped (your working tree is untouched):
  1. red:   the new tests fail on the current code (proves they capture the problem)
  2. green: with the fix, the new tests and the full existing suite pass
Output: evolution/patches/<id>/ {README.md, patch.diff, patch.json, trace.jsonl}.
Applying is a separate explicit step (`patch apply <id>`): it refuses stale patches, re-runs the
suite in place and rolls back automatically if anything fails.
"""
import datetime
import difflib
import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

from .. import ai, telemetry
from . import plugins
from .team import B, Member, S, arr, enum, obj

DEFAULTS = {
    "root": ".",
    "allowed_paths": ["shorts/", "storyteller.py"],
    "protected_paths": ["shorts/studio/engineer.py", "shorts/studio/qa.py", "shorts/studio/plugins.py",
                        "ai.json", "studio.json", ".env"],
    "sandbox_include": ["shorts", "tests", "storyteller.py", "requirements.txt"],
    "test_command": ["{python}", "-m", "unittest", "discover", "-s", "tests", "-p", "{pattern}"],
    "test_timeout_s": 600,
    "max_files": 6,
    "max_changed_lines": 250,
    "max_turns": 4,
    "max_context_chars": 60000,
    "max_cost_usd": 0.50,
    # Refuse to start (and spend) while the untouched suite is already red.
    "require_green_baseline": True,
    # File types fix edits may touch; the web-template builder widens this to html/json/js/css.
    "extensions": [".py"],
}
NEW_TEST = re.compile(r"^tests/test_evolved_[a-z0-9_]+\.py$")
SECRET_ENV = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL", re.I)


class PatchError(ValueError):
    pass


def settings(overrides=None):
    return {**DEFAULTS, **plugins.config().get("code_evolution", {}), **(overrides or {})}


def _root(cfg):
    return os.path.realpath(plugins.path(cfg["root"]))


def _patches_dir():
    return os.path.join(plugins.path(plugins.config()["evolution_dir"]), "patches")


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _journal(entry):
    from .evolve import _journal as journal
    journal({"type": "code", **entry})


def check_path(rel, cfg, kind):
    """Normalise a repo-relative path and enforce the edit boundaries. Returns the clean path."""
    rel = (rel or "").strip().replace("\\", "/")
    rel = rel[2:] if rel.startswith("./") else rel
    norm = posixpath.normpath(rel) if rel else ""
    if not rel or rel.startswith("/") or norm != rel or norm == ".." or norm.startswith("../"):
        raise PatchError(f"{rel!r}: must be a plain repo-relative path")
    if any(norm == p.rstrip("/") or norm.startswith(p.rstrip("/") + "/") for p in cfg["protected_paths"]):
        raise PatchError(f"{norm}: protected path")
    if kind == "test":
        if not NEW_TEST.match(norm):
            raise PatchError(f"{norm}: tests must be new files named tests/test_evolved_<name>.py")
    elif not any(norm == p or (p.endswith("/") and norm.startswith(p)) for p in cfg["allowed_paths"]):
        raise PatchError(f"{norm}: outside allowed_paths {cfg['allowed_paths']}")
    elif kind != "test" and not norm.endswith(tuple(cfg.get("extensions") or [".py"])):
        raise PatchError(f"{norm}: only {', '.join(cfg.get('extensions') or ['.py'])} files may be edited")
    root = _root(cfg)
    if not os.path.realpath(os.path.join(root, norm)).startswith(root + os.sep):
        raise PatchError(f"{norm}: escapes the repository")
    return norm


def build_patch(edits, cfg):
    """Apply find/replace edits in memory. Returns {"files": {path: {base_sha, before, after}}, "diff", "changed_lines"}."""
    root, files = _root(cfg), {}
    tests = 0
    for e in edits:
        kind = e.get("kind")
        path = check_path(e.get("path"), cfg, kind)
        abs_path = os.path.join(root, path)
        if path not in files:
            exists = os.path.exists(abs_path)
            if kind == "test" and exists:
                raise PatchError(f"{path}: already exists; existing tests are read-only")
            before = _read(abs_path) if exists else None
            files[path] = {"base_sha": _sha(before) if exists else None, "before": before,
                           "after": before if exists else "", "kind": kind}
        f = files[path]
        if f["kind"] != kind:
            raise PatchError(f"{path}: mixes fix and test edits")
        if cfg.get("new_files_only") and f["before"] is not None:
            raise PatchError(f"{path}: already exists; this build may only add new files")
        find, replace = e.get("find") or "", e.get("replace") or ""
        if f["before"] is None:
            if find:
                raise PatchError(f"{path}: does not exist; to create it use an empty find")
            f["after"] += replace
        else:
            n = f["after"].count(find) if find else 0
            if n != 1:
                raise PatchError(f"{path}: find text must match exactly once (matched {n})")
            f["after"] = f["after"].replace(find, replace, 1)
        tests += kind == "test"
    if not any(f["kind"] == "fix" for f in files.values()):
        raise PatchError("no fix edits")
    if not tests:
        raise PatchError("no regression test: add a new tests/test_evolved_<name>.py")
    if len(files) > cfg["max_files"]:
        raise PatchError(f"touches {len(files)} files (max {cfg['max_files']})")
    diff, changed = [], 0
    for path, f in sorted(files.items()):
        lines = list(difflib.unified_diff((f["before"] or "").splitlines(True), f["after"].splitlines(True),
                                          f"a/{path}" if f["before"] is not None else "/dev/null", f"b/{path}"))
        changed += sum(1 for ln in lines if ln[:1] in "+-" and ln[:3] not in ("+++", "---"))
        diff += lines
    if changed > cfg["max_changed_lines"]:
        raise PatchError(f"{changed} changed lines (max {cfg['max_changed_lines']})")
    for path, f in files.items():
        try:
            if path.endswith(".py"):
                compile(f["after"], path, "exec")
            elif path.endswith(".json"):
                json.loads(f["after"])
        except SyntaxError as e:
            raise PatchError(f"{path}: syntax error line {e.lineno}: {e.msg}") from None
        except ValueError as e:
            raise PatchError(f"{path}: invalid JSON: {e}") from None
    return {"files": files, "diff": "".join(diff), "changed_lines": changed}


def _env():
    return {k: v for k, v in os.environ.items() if not SECRET_ENV.search(k)} | {"PYTHONDONTWRITEBYTECODE": "1"}


def run_tests(cwd, cfg, pattern="test*.py"):
    cmd = [a.replace("{python}", sys.executable).replace("{pattern}", pattern) for a in cfg["test_command"]]
    try:
        p = subprocess.run(cmd, cwd=cwd, env=_env(), capture_output=True, text=True, timeout=cfg["test_timeout_s"])
        return {"pattern": pattern, "ok": p.returncode == 0, "code": p.returncode, "tail": (p.stdout + p.stderr)[-3000:]}
    except subprocess.TimeoutExpired:
        return {"pattern": pattern, "ok": False, "code": None, "tail": f"timeout after {cfg['test_timeout_s']}s"}


def _sandbox(cfg):
    """A throwaway copy of the repo (what the engineer's patches are tested in)."""
    root = _root(cfg)
    sandbox = tempfile.mkdtemp(prefix="studio-patch-")
    for item in cfg["sandbox_include"]:
        src = os.path.join(root, item)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(sandbox, item),
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "node_modules"))
        elif os.path.exists(src):
            shutil.copy2(src, os.path.join(sandbox, item))
    return sandbox


def baseline(cfg):
    """The full suite on an untouched sandbox copy. A patch cannot validate on a red baseline, so this is checked
    before any model call is paid for (four Nov 30 builds failed that way)."""
    sandbox = _sandbox(cfg)
    try:
        return run_tests(sandbox, cfg)
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def validate(patch, cfg):
    """Red/green in a sandbox copy. Returns {"ok", "red": [...], "green": [...], "suite": {...}}."""
    sandbox = _sandbox(cfg)
    try:
        tests = sorted(p for p, f in patch["files"].items() if f["kind"] == "test")
        for p in tests:
            _write(os.path.join(sandbox, p), patch["files"][p]["after"])
        red = [run_tests(sandbox, cfg, os.path.basename(p)) for p in tests]
        for p, f in patch["files"].items():
            if f["kind"] == "fix":
                _write(os.path.join(sandbox, p), f["after"])
        green = [run_tests(sandbox, cfg, os.path.basename(p)) for p in tests]
        suite = run_tests(sandbox, cfg)
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)
    problems = [f"{r['pattern']} passes before the fix, so it does not reproduce the problem" for r in red if r["ok"]]
    problems += [f"{g['pattern']} still fails with the fix" for g in green if not g["ok"]]
    problems += [] if suite["ok"] else ["the full test suite fails with the fix"]
    return {"ok": not problems, "problems": problems, "red": red, "green": green, "suite": suite}


class Engineer(Member):
    key = "engineer"
    title = "Engineer"
    schema_name = "code_patch"

    def schema(self, **_):
        return obj(summary=S, root_cause=S, risk=enum(["low", "medium", "high"]), need_files=arr(S), give_up=B,
                   edits=arr(obj(kind=enum(["fix", "test"]), path=S, find=S, replace=S)))

    def instructions(self, **_):
        return """You are the studio's senior Python engineer. You fix recurring production failures of a
short-video pipeline with the smallest safe change, test first.

Each turn, return exactly one of:
- need_files: up to 4 repo paths you must read before patching (edits empty). Only ask when needed.
- edits: a patch. kind "fix" edits change source: `find` is an exact, unique snippet of the current
  file (copy it verbatim, including indentation) and `replace` its new text. kind "test" edits create
  ONE new unittest module tests/test_evolved_<snake_name>.py (find "", replace = whole file).
- give_up true (with summary) when the problem is not fixable in code (e.g. it is a content/playbook
  quality issue or needs data you cannot get).

Rules: the test must reproduce the failure, i.e. fail on the current code and pass with your fix.
Tests run offline with no API keys: use fakes/stubs, never network or real AI calls, keep them under
a second. Never weaken quality gates, delete checks, or special-case the test. Keep diffs small.
If a previous attempt is shown with its test output, fix what it reports."""


def _index(cfg):
    root, out = _root(cfg), []
    for base in cfg["allowed_paths"] + list(cfg.get("read_paths") or []) + ["tests/"]:
        top = os.path.join(root, base)
        if os.path.isfile(top):
            out.append(base)
            continue
        for dirpath, dirs, names in os.walk(top):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", "node_modules")]
            exts = tuple(set(cfg.get("extensions") or [".py"]) | {".py"})
            out += [os.path.relpath(os.path.join(dirpath, n), root).replace(os.sep, "/") for n in names if n.endswith(exts)]
    return sorted(set(out))


def _context(paths, cfg, index):
    root, out, used = _root(cfg), {}, 0
    for p in paths:
        p = (p or "").strip().lstrip("./")
        if p not in index or p in out:
            continue
        text = _read(os.path.join(root, p))
        if used + len(text) > cfg["max_context_chars"]:
            text = text[: max(0, cfg["max_context_chars"] - used)] + "\n# ... truncated (context budget)"
        out[p] = text
        used += len(text)
        if used >= cfg["max_context_chars"]:
            break
    return out


def _proposal_key(text):
    m = re.search(r"recurring `([^`]+)`", text)
    return m.group(1) if m else ""


def fix(proposal_path, log=print, overrides=None):
    """Run the engineer on one proposal. Returns the patch record (status validated | failed | declined | blocked).

    overrides: per-call boundaries on top of `code_evolution` (the in-run graphics builder narrows
    allowed_paths to the template package and sets new_files_only)."""
    cfg = settings(overrides)
    proposal = _read(proposal_path)
    index = _index(cfg)
    files = _context(re.findall(r"[\w./-]+\.(?:py|html|json|js|css)\b", proposal), cfg, index)
    pid = f"patch-{datetime.datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"
    out_dir = os.path.join(_patches_dir(), pid)
    exporters, _ = plugins.exporters()
    record = {"id": pid, "proposal": os.path.relpath(proposal_path, plugins.path(".")),
              "proposal_key": _proposal_key(proposal), "status": "failed", "attempts": []}
    history, patch = [], None
    if cfg.get("require_green_baseline", True):
        base = baseline(cfg)
        if not base["ok"]:
            record.update(status="blocked", cost_usd=0.0, reason="baseline test suite is red before any patch: "
                                                                  + base["tail"][-400:])
            save(record, None, out_dir)
            log("  blocked: the test suite already fails; fix that first (no model call made)")
            return record
    with telemetry.Tracer(out_dir, pid, exporters, metadata={"kind": "code_evolution"}) as tracer:
        for turn in range(cfg["max_turns"]):
            if tracer.cost_usd >= cfg["max_cost_usd"]:
                record["reason"] = f"cost cap ${cfg['max_cost_usd']} reached"
                break
            prompt = json.dumps({"proposal": proposal, "repo_index": index, "files": files, "previous_attempts": history},
                                indent=1)
            try:
                with tracer.span("code.turn", turn=turn + 1):
                    out = Engineer().ask(tracer, prompt)
            except ai.AIError as e:
                record["reason"] = f"engineer failed: {e}"
                break
            record.update(summary=out.get("summary"), root_cause=out.get("root_cause"), risk=out.get("risk"))
            if out.get("give_up"):
                record.update(status="declined", reason=out.get("summary"))
                break
            if not out.get("edits"):
                asked = [(p or "").strip().lstrip("./") for p in out.get("need_files") or []]
                more = _context(asked, cfg, index)
                files.update({k: v for k, v in more.items() if k not in files})
                step = {"turn": turn + 1, "read": sorted(more)}
                refused = [p for p in asked if p not in index]
                if refused:
                    step["not_readable"] = refused[:8]
                    step["note"] = "only files listed in repo_index can be read; write the patch with what you have"
                if not more and not refused:
                    step["note"] = "you already have every file you asked for; write the patch now"
                history.append(step)
                log(f"  turn {turn + 1}: reading {', '.join(sorted(more)) or '(nothing valid)'}")
                continue
            with tracer.span("code.validate", turn=turn + 1) as span:
                try:
                    patch = build_patch(out["edits"], cfg)
                    v = validate(patch, cfg)
                except PatchError as e:
                    patch, v = None, {"ok": False, "problems": [f"rejected by boundaries: {e}"]}
                span.set(ok=v["ok"], problems=v["problems"])
            attempt = {"turn": turn + 1, "summary": out.get("summary"), "problems": v["problems"],
                       "test_output": [r["tail"][-1200:] for r in v.get("green", []) + v.get("red", [])
                                       + ([v["suite"]] if v.get("suite") and not v["suite"]["ok"] else [])]}
            record["attempts"].append({k: attempt[k] for k in ("turn", "summary", "problems")})
            log(f"  turn {turn + 1}: " + ("validated (red -> green, full suite passes)" if v["ok"]
                                         else "; ".join(v["problems"])))
            if v["ok"]:
                record.update(status="validated", validation=v)
                break
            history.append(attempt)
    record["cost_usd"] = round(tracer.cost_usd, 6)
    save(record, patch, out_dir)
    _journal({"patch": pid, "proposal_key": record["proposal_key"], "status": record["status"],
              "cost_usd": record["cost_usd"]})
    return record


def save(record, patch, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    if patch:
        record["changed_lines"] = patch["changed_lines"]
        record["files"] = {p: {"base_sha": f["base_sha"], "kind": f["kind"], "after": f["after"]}
                           for p, f in patch["files"].items()}
        _write(os.path.join(out_dir, "patch.diff"), patch["diff"])
    _write(os.path.join(out_dir, "patch.json"), json.dumps(record, indent=1))
    lines = [f"# {record['id']}: {record['status']}", "", f"**Proposal:** `{record['proposal']}`  ",
             f"**Summary:** {record.get('summary') or '-'}  ", f"**Root cause:** {record.get('root_cause') or '-'}  ",
             f"**Risk:** {record.get('risk') or '-'}  ", f"**Cost:** ${record['cost_usd']:.4f}", ""]
    if record.get("reason"):
        lines += [f"**Reason:** {record['reason']}", ""]
    for a in record["attempts"]:
        lines.append(f"- attempt {a['turn']}: " + ("; ".join(a["problems"]) or "validated"))
    if patch:
        lines += ["", "## Diff", "", "```diff", patch["diff"].rstrip(), "```"]
    if record["status"] == "validated":
        lines += ["", f"Apply with `python -m shorts.studio patch apply {record['id']}` "
                      f"(re-runs the suite and rolls back on failure)."]
    _write(os.path.join(out_dir, "README.md"), "\n".join(lines) + "\n")


def load(pid):
    path = os.path.join(_patches_dir(), pid, "patch.json")
    if not os.path.exists(path):
        raise PatchError(f"no patch {pid}")
    return json.loads(_read(path))


def patches():
    d = _patches_dir()
    return [load(p) for p in sorted(os.listdir(d)) if os.path.exists(os.path.join(d, p, "patch.json"))] \
        if os.path.isdir(d) else []


def apply(pid, log=print, overrides=None):
    """Apply a validated patch to the working tree; roll back if the suite fails afterwards."""
    cfg, rec = settings(overrides), load(pid)
    if rec["status"] != "validated":
        raise PatchError(f"{pid} is {rec['status']}; only validated patches can be applied")
    root, backups = _root(cfg), {}
    for p, f in rec["files"].items():
        abs_path = os.path.join(root, check_path(p, cfg, f["kind"]))
        exists = os.path.exists(abs_path)
        current = _sha(_read(abs_path)) if exists else None
        if current != f["base_sha"]:
            raise PatchError(f"{p} changed since the patch was made; re-run `fix` on the proposal")
        backups[abs_path] = _read(abs_path) if exists else None
    for p, f in rec["files"].items():
        _write(os.path.join(root, p), f["after"])
    result = run_tests(root, cfg)
    if not result["ok"]:
        for abs_path, text in backups.items():
            if text is None:
                os.remove(abs_path)
            else:
                _write(abs_path, text)
        rec.update(status="rolled_back", apply_output=result["tail"])
    else:
        rec["status"] = "applied"
    rec["status_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    _write(os.path.join(_patches_dir(), pid, "patch.json"), json.dumps(rec, indent=1))
    _journal({"patch": pid, "status": rec["status"]})
    log(f"{pid}: {rec['status']}")
    return rec


def revert(pid, reason="", overrides=None):
    """Undo an applied patch that only created files (a later gate - lint, smoke render - failed)."""
    cfg, rec = settings(overrides), load(pid)
    if rec["status"] != "applied":
        raise PatchError(f"{pid} is {rec['status']}; only applied patches can be reverted")
    if any(f["base_sha"] is not None for f in rec["files"].values()):
        raise PatchError(f"{pid} edits existing files; revert it with version control")
    root = _root(cfg)
    for p in rec["files"]:
        abs_path = os.path.join(root, check_path(p, cfg, rec["files"][p]["kind"]))
        if os.path.exists(abs_path):
            os.remove(abs_path)
    rec.update(status="rolled_back", reason=reason)
    _write(os.path.join(_patches_dir(), pid, "patch.json"), json.dumps(rec, indent=1))
    _journal({"patch": pid, "status": "rolled_back", "reason": reason})
    return rec


def reject(pid, reason=""):
    rec = load(pid)
    rec.update(status="rejected", reason=reason or rec.get("reason"))
    _write(os.path.join(_patches_dir(), pid, "patch.json"), json.dumps(rec, indent=1))
    _journal({"patch": pid, "status": "rejected", "reason": reason})
    return rec
