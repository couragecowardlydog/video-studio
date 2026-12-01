"""Adopting open-source packages safely: vet, sandbox-test, install, record, and roll back.

The capability scout prefers a maintained open-source library over code the engineer writes from
scratch. Before a package enters the studio it must pass, in order:
  1. license on the allowlist (`adoption.licenses`; permissive only - copyleft can't ship in renders),
  2. maintained: a release within `adoption.max_age_days`,
  3. size under `adoption.max_size_mb`,
  4. `pip-audit` clean when pip-audit is installed (no known vulnerabilities),
  5. a sandbox install (`pip install --target` / `npm install --prefix`, install scripts disabled for
     npm) and an import test,
then it is installed for real at that exact version, pinned in `adoption.requirements` (Python) or
shorts/graphics/web/package.json (npm), and journalled in <evolution_dir>/adoptions.jsonl so
`rollback` can uninstall it. Network lookups and installs are injectable for tests.
"""
import datetime
import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

from ..core import ROOT
from . import plugins

WEB = os.path.join(ROOT, "shorts", "graphics", "web")
ECOSYSTEMS = ("pypi", "npm")
NAME = re.compile(r"^(@[a-z0-9][\w.-]*/)?[A-Za-z0-9][\w.-]{0,80}$")


class AdoptionError(ValueError):
    pass


def settings():
    return plugins.config()["adoption"]


def _journal_path():
    return os.path.join(plugins.path(plugins.config()["evolution_dir"]), "adoptions.jsonl")


def _journal(entry):
    path = _journal_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps({"at": datetime.datetime.now().isoformat(timespec="seconds"), **entry}) + "\n")


def history():
    path = _journal_path()
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def adopted():
    """{(ecosystem, name): entry} for packages currently adopted (not rolled back)."""
    out = {}
    for e in history():
        key = (e.get("ecosystem"), e.get("name"))
        if e.get("status") == "adopted":
            out[key] = e
        elif e.get("status") == "rolled_back":
            out.pop(key, None)
    return out


def _get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "shorts-studio/1 (capability scout)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def lookup(ecosystem, name, get=_get_json):
    """Registry metadata: {name, version, license, released, size_mb, summary, homepage}."""
    if ecosystem not in ECOSYSTEMS or not NAME.match(name or ""):
        raise AdoptionError(f"bad package {ecosystem}:{name}")
    if ecosystem == "pypi":
        d = get(f"https://pypi.org/pypi/{urllib.parse.quote(name)}/json")
        info, files = d["info"], d.get("urls") or []
        classifiers = [c.split("::")[-1].strip() for c in info.get("classifiers") or [] if c.startswith("License ::")]
        lic = info.get("license_expression") or ""
        if not lic or len(lic) > 80:
            lic = (info.get("license") or "") if len(info.get("license") or "") <= 80 else ""
        released = min((f.get("upload_time_iso_8601") or f.get("upload_time") or "" for f in files), default="")
        return {"ecosystem": ecosystem, "name": info["name"], "version": info["version"],
                "license": "; ".join(x for x in [lic, *classifiers] if x), "released": released[:10],
                "size_mb": round(max((f.get("size") or 0 for f in files), default=0) / 1e6, 2),
                "summary": (info.get("summary") or "")[:200],
                "homepage": info.get("home_page") or info.get("project_url")}
    d = get(f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@')}")
    version = d["dist-tags"]["latest"]
    v = d["versions"][version]
    lic = v.get("license") or d.get("license") or ""
    return {"ecosystem": ecosystem, "name": d["name"], "version": version,
            "license": lic if isinstance(lic, str) else lic.get("type", ""),
            "released": (d.get("time", {}).get(version) or "")[:10],
            "size_mb": round((v.get("dist", {}).get("unpackedSize") or 0) / 1e6, 2),
            "summary": (d.get("description") or "")[:200], "homepage": d.get("homepage")}


def vet(meta, cfg=None, today=None):
    """Problems that block adoption (empty = may go to the sandbox)."""
    cfg, today = cfg or settings(), today or datetime.date.today()
    out = []
    lic = (meta.get("license") or "").lower()
    if not lic:
        out.append("no declared license")
    elif re.search(r"\b(a?gpl|lgpl|sspl|cc-by-nc|commons clause|busl|proprietary)\b", lic) or not any(
            re.search(rf"\b{re.escape(a.lower())}\b", lic) for a in cfg["licenses"]):
        out.append(f"license '{meta.get('license')}' is not on the allowlist {cfg['licenses']}")
    try:
        age = (today - datetime.date.fromisoformat(meta.get("released") or "")).days
        if age > cfg["max_age_days"]:
            out.append(f"last release {meta['released']} is {age} days old (max {cfg['max_age_days']})")
    except ValueError:
        out.append("release date unknown")
    if (meta.get("size_mb") or 0) > cfg["max_size_mb"]:
        out.append(f"{meta['size_mb']} MB is over the {cfg['max_size_mb']} MB ceiling")
    return out


def _run(cmd, cwd=None, timeout=600):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr)[-1500:]


def module_name(name):
    return re.sub(r"[^A-Za-z0-9_]", "_", name.split("/")[-1]).lower()


def sandbox(meta, run=_run, module=None):
    """Install into a throwaway directory and import it. Returns problems."""
    eco, spec = meta["ecosystem"], f"{meta['name']}=={meta['version']}"
    with tempfile.TemporaryDirectory(prefix="adopt-") as tmp:
        if eco == "pypi":
            if shutil.which("pip-audit"):
                req = os.path.join(tmp, "req.txt")
                with open(req, "w") as f:
                    f.write(spec + "\n")
                code, out = run(["pip-audit", "-r", req, "--progress-spinner", "off"])
                if code:
                    return [f"pip-audit: {out[-400:]}"]
            code, out = run([sys.executable, "-m", "pip", "install", "--quiet", "--no-deps", "--target", tmp, spec])
            if code:
                return [f"sandbox install failed: {out[-400:]}"]
            mod = module or module_name(meta["name"])
            code, out = run([sys.executable, "-c", f"import sys; sys.path.insert(0, {tmp!r}); import {mod}"])
            return [f"import {mod} failed: {out[-400:]}"] if code else []
        spec = f"{meta['name']}@{meta['version']}"
        code, out = run(["npm", "install", "--prefix", tmp, "--ignore-scripts", "--no-audit", "--no-fund", spec])
        if code:
            return [f"sandbox npm install failed: {out[-400:]}"]
        code, out = run(["npm", "audit", "--prefix", tmp, "--audit-level=high", "--omit=dev"])
        if code:
            return [f"npm audit: {out[-400:]}"]
        return ([] if os.path.isdir(os.path.join(tmp, "node_modules", meta["name"]))
                else ["package missing after install"])


def adopt(ecosystem, name, why="", module=None, log=print, run=_run, get=_get_json):
    """Vet, sandbox-test and install a package. Returns the journal entry (status adopted | rejected)."""
    if not settings()["enabled"]:
        raise AdoptionError("adoption is disabled (studio.json adoption.enabled)")
    cfg = settings()
    meta = lookup(ecosystem, name, get=get)
    if (ecosystem, meta["name"]) in adopted():
        return {**adopted()[(ecosystem, meta["name"])], "status": "adopted", "note": "already adopted"}
    if ecosystem == "pypi":
        try:
            installed = importlib.metadata.version(meta["name"])
            return {**meta, "status": "available", "note": f"already installed ({installed}); nothing to adopt"}
        except importlib.metadata.PackageNotFoundError:
            pass
    problems = vet(meta, cfg) or sandbox(meta, run=run, module=module)
    if problems:
        entry = {**meta, "status": "rejected", "why": why, "problems": problems}
        _journal(entry)
        log(f"    adoption: {ecosystem}:{meta['name']} rejected - {problems[0]}")
        return entry
    if ecosystem == "pypi":
        code, out = run([sys.executable, "-m", "pip", "install", "--quiet", f"{meta['name']}=={meta['version']}"])
        if not code:
            with open(plugins.path(cfg["requirements"]), "a") as f:
                f.write(f"{meta['name']}=={meta['version']}  # adopted: {why[:80]}\n")
    else:
        code, out = run(["npm", "install", "--ignore-scripts", "--no-audit", "--no-fund", "--save-exact",
                         f"{meta['name']}@{meta['version']}"], cwd=WEB)
    entry = {**meta, "status": "adopted" if not code else "rejected", "why": why,
             **({"problems": [f"install failed: {out[-400:]}"]} if code else {})}
    _journal(entry)
    log(f"    adoption: {ecosystem}:{meta['name']}=={meta['version']} {entry['status']} ({meta['license']})")
    return entry


def rollback(ecosystem, name, reason="", run=_run):
    entry = adopted().get((ecosystem, name))
    if not entry:
        raise AdoptionError(f"{ecosystem}:{name} is not adopted")
    if ecosystem == "pypi":
        run([sys.executable, "-m", "pip", "uninstall", "-y", name])
        path = plugins.path(settings()["requirements"])
        if os.path.exists(path):
            with open(path) as f:
                keep = [ln for ln in f if not ln.lower().startswith(f"{name.lower()}==")]
            with open(path, "w") as f:
                f.writelines(keep)
    else:
        run(["npm", "uninstall", name], cwd=WEB)
    out = {"ecosystem": ecosystem, "name": name, "status": "rolled_back", "reason": reason}
    _journal(out)
    return out
