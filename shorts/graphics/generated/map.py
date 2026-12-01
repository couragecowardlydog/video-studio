"""Map: a real OpenStreetMap locator. Pins drop on the places the narrator names; a route follows real roads.

Places are geocoded, never guessed. `route` is "drive" or "walk" for a path routed along real roads
through every item in order (items without a label are invisible waypoints, so a researched route such
as a parade's can be traced street by street), "straight" for a plain connector drawn dashed (it is not a
route), or "none". If OSM is unreachable or a place is unknown, the map falls back to a schematic; if
routing fails, the connector is drawn dashed. A render never fails, and a guess never looks like a fact.
"""
import math

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from ...core import ACCENT, BG, FPS, GREY, RED, W, WHITE, ease_in_out, ease_out, font, log
from ...providers import osm
from ..text import accent_bar, fade, kicker_el, text_img
from . import register
from .base import Template

TOP, BOTTOM, PAD = 420, 1220, 150
DROP_S, ROUTE_S = 0.35, 0.9
MODES = ("none", "drive", "walk", "straight")


def route_mode(value):
    if value is True:
        return "straight"
    return value if value in MODES[1:] else None


@register
class Map(Template):
    name = "map"
    purpose = ("a real OpenStreetMap map that drops a pin on each labelled place; route 'drive'/'walk' traces "
               "the real roads through every item in order (unlabelled items are invisible waypoints)")
    use_when = ("the narrator says where it happens, or follows a researched route between named places; "
                "a place may be a street corner written 'A and B, City'")
    item_fields = ("place",)
    min_items, max_items = 1, 8
    example = {"template": "map", "title": "The parade route", "route": "walk",
               "items": [{"place": "Central Park West and West 77th Street, New York", "label": "Start",
                          "cue": "77th street"},
                         {"place": "Columbus Circle, New York"},
                         {"place": "Central Park South and 6th Avenue, New York"},
                         {"place": "6th Avenue and West 34th Street, New York"},
                         {"place": "West 34th Street and 7th Avenue, New York", "label": "Macy's",
                          "cue": "herald square"}]}

    @classmethod
    def problems(cls, spec, vo=""):
        out = super().problems(spec, vo)
        items = spec.get("items") or []
        if items and not any(str(i.get("label", "")).strip() for i in items):
            out.append("map needs at least one labelled place")
        mode = spec.get("route")
        if mode not in (None, False, True, *MODES):
            out.append(f"route must be one of {list(MODES)}")
        if route_mode(mode) and len(items) < 2:
            out.append("a route needs at least 2 places")
        return out

    def setup(self):
        h = BOTTOM - TOP
        self.mode = route_mode(self.spec.get("route"))
        try:
            coords = [osm.geocode(i["place"]) for i in self.items]
        except OSError as e:
            log(f"    map: geocoding failed ({e}); drawing a schematic")
            coords = [None]
        self.base, self.dashed = None, self.mode == "straight"
        missing = [i["place"] for i, c in zip(self.items, coords) if c is None]
        if missing and coords != [None]:
            log(f"    map: OSM does not know {missing}; drawing a schematic")
        if all(coords):
            legs = self._legs(coords) if self.mode else []
            try:
                self.base, self.points, self.legs = self._tiles(coords, legs, h)
            except OSError as e:
                log(f"    map: tiles unavailable ({e}); drawing a schematic")
        if self.base is None:
            self.dashed = True
            self.base, self.points = self._schematic(h)
            self.legs = [[p, q] for p, q in zip(self.points, self.points[1:])] if self.mode else []
        n = len(self.items)
        step = min(1.0, 0.6 * self.duration / n)
        self.stops, last = [], 0.3
        for k, item in enumerate(self.items):
            t = max(last, self.cue(item, 0.4 + k * step) - 0.1)
            last = t + (0.3 if item.get("label") else 0.15)
            label = text_img(item["label"], font("bold", 40), WHITE) if item.get("label") else None
            self.stops.append({"t": t, "xy": self.points[k], "label": label})
        self.pins = [s for s in self.stops if s["label"]]
        hi = self.spec.get("highlight", -1)
        self.hot = self.stops[hi] if 0 <= hi < n and self.stops[hi]["label"] else (
            self.pins[-1] if len(self.pins) > 1 else None)
        # A leg starts growing when its start is reached and arrives as its end pin drops.
        self.reveal = [(a["t"] + DROP_S * 0.5, max(b["t"] + DROP_S, a["t"] + DROP_S + ROUTE_S * 0.6))
                       for a, b in zip(self.stops, self.stops[1:])]
        self.events = [(p["t"] + DROP_S, "hit") for p in self.pins]
        self.els = [accent_bar(72, 300, 96, 8, 0.05), kicker_el(self.spec.get("title", ""), 72, 332, 0.1)]

    def _legs(self, coords):
        """Lat/lon polylines between consecutive items along real roads (straight + dashed if unroutable)."""
        if self.mode == "straight":
            return [[a, b] for a, b in zip(coords, coords[1:])]
        legs = []
        for a, b in zip(coords, coords[1:]):
            try:
                path = osm.route(a, b, self.mode)
            except (OSError, ValueError, KeyError) as e:
                log(f"    map: routing failed ({e})")
                path = None
            if not path:
                log(f"    map: no {self.mode} route between two places; drawing a dashed connector")
                self.dashed = True
                path = [a, b]
            legs.append([a, *path, b])
        return legs

    def _tiles(self, coords, legs, h):
        everything = list(coords) + [p for leg in legs for p in leg]
        for z in range(17, 2, -1):
            px = [osm.world_px(lat, lon, z) for lat, lon in everything]
            xs, ys = [p[0] for p in px], [p[1] for p in px]
            if max(xs) - min(xs) <= W - 2 * PAD and max(ys) - min(ys) <= h - 2 * PAD:
                break
        if len(everything) == 1:
            z = 14
            px = [osm.world_px(*coords[0], z)]
            xs, ys = [px[0][0]], [px[0][1]]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        x0, y0 = cx - W / 2, cy - h / 2
        img = Image.new("RGB", (W, h))
        for tx in range(int(x0 // osm.TILE), int((x0 + W) // osm.TILE) + 1):
            for ty in range(int(y0 // osm.TILE), int((y0 + h) // osm.TILE) + 1):
                if 0 <= ty < 2 ** z:
                    t = Image.open(osm.tile(z, tx % 2 ** z, ty)).convert("RGB")
                    img.paste(t, (int(tx * osm.TILE - x0), int(ty * osm.TILE - y0)))
        # Newsroom look: desaturated, darkened base so the accent pins and route carry the eye.
        img = ImageEnhance.Brightness(ImageEnhance.Color(img).enhance(0.15)).enhance(0.55).convert("RGBA")
        credit, pad = text_img("© OpenStreetMap contributors", font("regular", 24), GREY, shadow=False)
        img.alpha_composite(credit, (W - credit.width + pad - 24, h - credit.height + pad - 14))
        to_px = lambda p: (osm.world_px(p[0], p[1], z)[0] - x0, osm.world_px(p[0], p[1], z)[1] - y0 + TOP)
        return self._frame(img), [to_px(c) for c in coords], [[to_px(p) for p in leg] for leg in legs]

    def _schematic(self, h):
        img = Image.new("RGBA", (W, h), BG + (255,))
        d = ImageDraw.Draw(img)
        for x in range(0, W, 90):
            d.line((x, 0, x, h), fill=(255, 255, 255, 18), width=1)
        for y in range(0, h, 90):
            d.line((0, y, W, y), fill=(255, 255, 255, 18), width=1)
        n = len(self.items)
        pts = [(PAD + (W - 2 * PAD) * (k / max(1, n - 1) if n > 1 else 0.5),
                TOP + PAD + (h - 2 * PAD) * (k / max(1, n - 1) if n > 1 else 0.5)) for k in range(n)]
        return self._frame(img), pts

    @staticmethod
    def _frame(img):
        """Soft-edged map panel on a transparent full frame."""
        mask = Image.new("L", img.size, 0)
        ImageDraw.Draw(mask).rectangle((0, 40, img.width, img.height - 40), fill=255)
        img.putalpha(mask.filter(ImageFilter.GaussianBlur(28)))
        full = Image.new("RGBA", (W, 1920), (0, 0, 0, 0))
        full.alpha_composite(img, (0, TOP))
        return full

    def settled(self):
        return max([self.stops[-1]["t"] + DROP_S] + [e for _, e in self.reveal]) + 0.4

    @staticmethod
    def _partial(points, r):
        """The first fraction r (by length) of a polyline."""
        seg = [math.dist(p, q) for p, q in zip(points, points[1:])]
        want, out = sum(seg) * r, [points[0]]
        for (p, q), s in zip(zip(points, points[1:]), seg):
            if want >= s:
                out.append(q)
                want -= s
                continue
            if s:
                out.append((p[0] + (q[0] - p[0]) * want / s, p[1] + (q[1] - p[1]) * want / s))
            break
        return out

    def _line(self, d, pts, color):
        if not self.dashed:
            d.line(pts, fill=color, width=12, joint="curve")
            return
        dash, gap, on, left = 26, 18, True, 26
        for p, q in zip(pts, pts[1:]):
            s, pos = math.dist(p, q), 0.0
            while s and pos < s:
                step = min(left, s - pos)
                a = (p[0] + (q[0] - p[0]) * pos / s, p[1] + (q[1] - p[1]) * pos / s)
                b = (p[0] + (q[0] - p[0]) * (pos + step) / s, p[1] + (q[1] - p[1]) * (pos + step) / s)
                if on:
                    d.line((a, b), fill=color, width=10)
                pos, left = pos + step, left - step
                if left <= 0:
                    on, left = not on, (gap if on else dash)

    def draw(self, canvas, f):
        t = f / FPS
        a = self.fade(t) * ease_out(t / 0.35)
        canvas.alpha_composite(fade(self.base, a))
        for e in self.els:
            e.draw(canvas, e.alpha(t) * self.fade(t))
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for leg, (start, end) in zip(self.legs, self.reveal):
            r = ease_in_out((t - start) / max(0.1, end - start))
            if r > 0:
                self._line(d, self._partial(leg, r), ACCENT + (255,))
        for p in self.pins:
            s = ease_out((t - p["t"]) / DROP_S)
            if s <= 0:
                continue
            x, y = p["xy"]
            y -= 60 * (1 - s)
            color = RED if p is self.hot else ACCENT
            d.ellipse((x - 26, y - 26, x + 26, y + 26), fill=WHITE + (int(255 * s),))
            d.ellipse((x - 17, y - 17, x + 17, y + 17), fill=color + (int(255 * s),))
        canvas.alpha_composite(fade(layer, self.fade(t)))
        for p in self.pins:
            s = ease_out((t - p["t"] - 0.15) / 0.3)
            if s > 0:
                img, pad = p["label"]
                x, y = p["xy"]
                lx = min(max(24, x - img.width / 2), W - img.width - 24)
                ly = y - 36 - img.height + pad if y - 120 > TOP else y + 30 - pad
                canvas.alpha_composite(fade(img, s * self.fade(t)), (int(lx), int(ly)))
