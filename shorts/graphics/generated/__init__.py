"""Code-generated graphic beats: a registry of reusable templates the picture editor can plan with.

Every module in this package is imported on load; a module adds a template with `@register`. The
catalogue (for agent prompts), validation and the renderer all read the same registry, so a new
template is usable everywhere the moment its file exists - including later in the same run, via reload().
Web templates (HTML/GSAP folders under shorts/graphics/web/templates/) are registered by web.py the same way.
"""
import importlib
import pkgutil

from .base import Template, spoken

TEMPLATES = {}


def register(cls):
    TEMPLATES[cls.name] = cls
    return cls


def catalog():
    return [cls.describe() for cls in TEMPLATES.values()]


def problems(spec, vo=""):
    cls = TEMPLATES.get((spec or {}).get("template"))
    if not cls:
        return [f"unknown graphic template {(spec or {}).get('template')!r}; use one of {sorted(TEMPLATES)}"]
    return cls.problems(spec, vo)


def build(beat, frames, tokens=(), t0=0.0):
    return TEMPLATES[beat["graphic"]["template"]](beat["graphic"], frames, tokens, t0)


def reload():
    """Import template modules added since startup (the engineer can add one mid-run). Returns new names."""
    before = set(TEMPLATES)
    importlib.invalidate_caches()
    for mod in pkgutil.iter_modules(__path__):
        if mod.name != "base":
            importlib.import_module(f"{__name__}.{mod.name}")
    importlib.import_module(f"{__name__}.web").discover()
    return sorted(set(TEMPLATES) - before)


reload()

__all__ = ["TEMPLATES", "Template", "build", "catalog", "problems", "register", "reload", "spoken"]
