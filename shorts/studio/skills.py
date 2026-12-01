"""The skills library: how-to recipes for every capability the studio has, so agents know WHEN to use what.

A skill is shorts/skills/<name>/SKILL.md: a small frontmatter (name, kind, lane, code, use_when, inputs)
and a body with when-to-use guidance and pitfalls learned in production. The catalog merges these with
the live registries - graphic templates (Python and web) and toolkit tools - so a capability built
mid-run appears immediately, and a capability without a recipe still appears with its own description.
Every successful build writes a recipe (`write_for`), so the library grows with the studio.
"""

import os
import re
from collections import Counter

from ..core import ROOT

DIR = os.path.join(ROOT, "shorts", "skills")
FRONT = re.compile(r"^---\n(.*?)\n---\n?(.*)$", re.S)


def parse(text):
    m = FRONT.match(text)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            continue
        meta[key.strip()] = value.strip()
    return meta, m.group(2)


def _section(body, title):
    m = re.search(rf"^## {re.escape(title)}[^\n]*\n(.*?)(?=^## |\Z)", body, re.S | re.M)
    return [ln.strip()[2:].strip() for ln in (m.group(1).splitlines() if m else []) if ln.strip().startswith("- ")]


def load_all(root=None):
    root = root or DIR
    out = {}
    if not os.path.isdir(root):
        return out
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name, "SKILL.md")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            meta, body = parse(f.read())
        out[meta.get("name", name)] = {**meta, "path": os.path.relpath(path, ROOT),
                                       "pitfalls": _section(body, "Pitfalls")}
    return out


def catalog(root=None, graphics_only=False):
    """Every graphic template (with its recipe's pitfalls), toolkit tool and other recipe."""
    from ..graphics import generated
    from . import toolkit
    recipes = load_all(root)
    out = []
    for entry in generated.catalog():
        r = recipes.pop(entry["template"], {})
        out.append({**entry, "pitfalls": r.get("pitfalls", []), "skill": r.get("path")})
    if graphics_only:
        return out
    for tool in toolkit.catalog():
        r = recipes.pop(tool["name"], {})
        out.append({"tool": tool["name"], "shows": tool["description"], "pitfalls": r.get("pitfalls", []),
                    "skill": r.get("path")})
    out += [{"skill": r["path"], "name": n, "kind": r.get("kind"), "use_when": r.get("use_when", ""),
             "pitfalls": r.get("pitfalls", [])} for n, r in recipes.items()]
    return out


def brief(root=None):
    """One line per capability, for the producer's and the scout's prompts."""
    lines = []
    for c in catalog(root):
        name = c.get("template") or c.get("tool") or c.get("name")
        lines.append(f"- {name}: {c.get('use_when') or c.get('shows', '')}"[:260])
    return "\n".join(lines)


def write_for(name, kind, code, use_when, inputs, body="", root=None):
    """Write a recipe for a newly built capability (never overwrites an existing one). Returns its path."""
    root = root or DIR
    path = os.path.join(root, re.sub(r"[^a-z0-9_]+", "_", name.lower()), "SKILL.md")
    if os.path.exists(path):
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"---\nname: {name}\nkind: {kind}\ncode: {code}\nuse_when: {use_when}\ninputs: {inputs}\n---\n# "
                f"{name}\n\n{body.strip()}\n\n## Pitfalls (learned)\n")
    return path


def usage(runs):
    """{template: {"runs", "mean_fitness"}} - how often each capability is chosen and how those videos score."""
    from .evolve import run_fitness
    used, fits = Counter(), {}
    for r in runs:
        f = run_fitness(r)
        for name in set(r.get("graphics_used") or []):
            used[name] += 1
            if f is None:
                continue
            fits.setdefault(name, []).append(f)
    return {n: {"runs": c, "mean_fitness": round(sum(fits.get(n, [])) / len(fits[n]), 3) if fits.get(n) else None}
            for n, c in used.most_common()}
