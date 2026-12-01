"""Web templates (HyperFrames HTML/GSAP) registered as ordinary graphic templates.

Each folder in shorts/graphics/web/templates/ with a template.json becomes a Template subclass named
after it, so the director's catalogue, story validation and compose use it like any Python template.
The folder may hold a prepare.py with `prepare(tpl) -> {"data", "assets", "settled", "events"}` that
does the Python-side groundwork (geocoding, tiles, projections) before the browser renders.

Rendering happens once in setup(); draw() composites the cached transparent frame. If the web lane is
unavailable or the render fails, the template's `fallback` Python template draws the beat instead,
so a render never fails because of the browser.
"""
import importlib.util
import json
import os

from PIL import Image

from ...core import FPS, log
from .. import web_render
from ..text import fade
from . import TEMPLATES, register
from .base import Template


class WebTemplate(Template):
    engine = "web"
    folder = ""
    fallback = ""
    settle_s = None

    @classmethod
    def describe(cls):
        return {**super().describe(), "engine": "web"}

    @classmethod
    def problems(cls, spec, vo=""):
        out = super().problems(spec, vo)
        if not web_render.available() and cls.fallback not in TEMPLATES:
            out.append(f"{cls.name} needs the web lane (node + shorts/graphics/web/node_modules)")
        if cls.fallback in TEMPLATES:
            out += [p for p in TEMPLATES[cls.fallback].problems({**spec, "template": cls.fallback}, vo)
                    if p not in out]
        return out

    def setup(self):
        self.paths, self.delegate, self._img = [], None, (None, None)
        try:
            if not web_render.available():
                raise RuntimeError("web lane not installed")
            ready = self._prepare()
            try:
                self._render(ready)
            finally:
                for path in ready.get("cleanup", []):
                    if os.path.exists(path):
                        os.remove(path)
        except Exception as e:  # noqa: BLE001 - any browser/prepare failure falls back to Python
            if self.fallback not in TEMPLATES:
                raise
            log(f"    web: {self.name} unavailable ({e}); drawing with {self.fallback}")
            self.delegate = TEMPLATES[self.fallback]({**self.spec, "template": self.fallback}, self.frames, self.tokens)
            self.events = self.delegate.events

    def _render(self, ready):
        n = max(1, len(self.items))
        data = {"title": self.spec.get("title", ""), "note": self.spec.get("note", ""),
                "highlight": self.spec.get("highlight", -1), "duration": self.duration,
                "items": [{**i, "at": self.cue(i, 0.4 + k * 0.6 * self.duration / n)} for k, i in enumerate(self.items)],
                **ready.get("data", {})}
        self.paths = web_render.render(self.name, data, self.duration, ready.get("assets", {}))
        self.events = list(ready.get("events", []))
        self.settle_s = ready.get("settled") or self.settle_s

    def _prepare(self):
        path = os.path.join(self.folder, "prepare.py")
        if not os.path.exists(path):
            return {}
        spec = importlib.util.spec_from_file_location(f"shorts_web_{self.name}_prepare", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.prepare(self) or {}

    def settled(self):
        if self.delegate:
            return self.delegate.settled()
        return min(self.duration, self.settle_s) if self.settle_s else self.duration

    def frame_state(self, f):
        if self.delegate:
            return self.delegate.frame_state(f)
        return super().frame_state(f)

    def draw(self, canvas, f):
        if self.delegate:
            return self.delegate.draw(canvas, f)
        k = min(f, len(self.paths) - 1)
        if self._img[0] != k:
            self._img = (k, Image.open(self.paths[k]).convert("RGBA"))
        canvas.alpha_composite(fade(self._img[1], self.fade(f / FPS)))


def discover():
    """Register every web template folder not yet registered. Returns the new names."""
    added = []
    if not os.path.isdir(web_render.TEMPLATES):
        return added
    for name in sorted(os.listdir(web_render.TEMPLATES)):
        folder = os.path.join(web_render.TEMPLATES, name)
        meta = os.path.join(folder, "template.json")
        if name in TEMPLATES or not os.path.exists(meta):
            continue
        with open(meta) as f:
            m = json.load(f)
        attrs = {"name": name, "folder": folder, "purpose": m.get("purpose", ""), "use_when": m.get("use_when", ""),
                 "item_fields": tuple(m.get("item_fields", ())), "min_items": m.get("min_items", 1),
                 "max_items": m.get("max_items", 1), "numeric": m.get("numeric", False),
                 "example": {"template": name, **m.get("example", {})}, "fallback": m.get("fallback", "")}
        register(type(f"Web_{name}", (WebTemplate,), attrs))
        added.append(name)
    return added


discover()
