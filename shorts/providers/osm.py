"""OpenStreetMap: geocoding (Nominatim), road routing (OSRM on routing.openstreetmap.de) and raster
tiles, cached on disk, for generated map graphics.

Both services are free under the OSM usage policies: identify the app, stay at ~1 request/second for
geocoding, cache everything, and credit "© OpenStreetMap contributors" on screen (the map template does).
"""
import json
import math
import os
import re
import time
import urllib.parse
import urllib.request

from ..core import ROOT

UA = "Video-editing-shorts/0.1 (personal research prototype)"
TILE = 256
CACHE = os.path.join(ROOT, "media", "maps")
_last = [0.0]


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def _throttle():
    wait = 1.1 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()


CORNER = re.compile(r"^(?P<a>[^,]+?)\s+(?:and|&|at)\s+(?P<b>[^,]+?),\s*(?P<area>.+)$", re.I)
MEET_M = 30     # two streets meet where their way vertices (nearly) coincide


def _search(query, **extra):
    _throttle()
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": query, "format": "json", "limit": 5, **extra})
    return json.loads(_get(url))


def _street(name, area):
    hits = _search(f"{name}, {area}", limit=40, polygon_geojson=1, dedupe=0)
    return [(lat, lon) for h in hits if h.get("geojson", {}).get("type") == "LineString"
            for lon, lat in h["geojson"]["coordinates"]]


def _metres(a, b):
    return math.hypot((a[0] - b[0]) * 111320, (a[1] - b[1]) * 111320 * math.cos(math.radians(a[0])))


def intersection(a, b, area):
    """(lat, lon) where streets a and b meet in area, or None. Nominatim can't geocode corners, and news
    gives routes as corners ("Central Park West at 77th Street"): fetch both streets' segments and take
    the vertex they share. Streets that don't meet (or a name that matched another road) give None."""
    sa, sb = _street(a, area), _street(b, area)
    if not sa or not sb:
        return None
    d, p = min((_metres(x, y), x) for x in sa for y in sb)
    return p if d <= MEET_M else None


def geocode(query, cache=CACHE):
    """(lat, lon) for a place name or a street corner ("A and B, City"), or None when OSM does not know it."""
    path = os.path.join(cache, "geocode.json")
    known = json.load(open(path)) if os.path.exists(path) else {}
    if query not in known:
        corner = CORNER.match(query)
        hit = intersection(corner["a"], corner["b"], corner["area"]) if corner else None
        if hit is None:
            found = best(_search(query), query)
            hit = (float(found["lat"]), float(found["lon"])) if found else None
        known[query] = list(hit) if hit else None
        os.makedirs(cache, exist_ok=True)
        with open(path, "w") as f:
            json.dump(known, f, indent=1)
    return tuple(known[query]) if known[query] else None


BROAD = {"county", "state", "region", "province", "country", "state_district"}


def best(hits, query):
    """Nominatim ranks "Chester, Pennsylvania" as Chester County; a story naming a place means the place,
    so prefer the first specific hit unless the query itself asks for the county/state."""
    if not hits:
        return None
    asks_broad = any(w in query.lower() for w in BROAD)
    return next((h for h in hits if asks_broad or h.get("addresstype") not in BROAD), hits[0])


def world_px(lat, lon, z):
    """Web-Mercator pixel coordinates at zoom z."""
    n = TILE * 2 ** z
    s = math.sin(math.radians(max(-85.0, min(85.0, lat))))
    return (lon + 180) / 360 * n, (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n


def tile(z, x, y, cache=CACHE):
    """Path of the cached PNG tile (downloaded on first use)."""
    path = os.path.join(cache, "tiles", str(z), str(x), f"{y}.png")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = _get(f"https://tile.openstreetmap.org/{z}/{x}/{y}.png")
        with open(path, "wb") as f:
            f.write(data)
    return path


ROUTERS = {"drive": "routed-car/route/v1/driving", "walk": "routed-foot/route/v1/foot"}


def route(a, b, mode, cache=CACHE):
    """[(lat, lon), ...] along real roads from a to b ('drive' or 'walk'), or None if no route exists."""
    path = os.path.join(cache, "routes.json")
    known = json.load(open(path)) if os.path.exists(path) else {}
    key = f"{mode}:{a[0]:.5f},{a[1]:.5f}:{b[0]:.5f},{b[1]:.5f}"
    if key not in known:
        _throttle()
        url = (f"https://routing.openstreetmap.de/{ROUTERS[mode]}/{a[1]},{a[0]};{b[1]},{b[0]}"
               "?overview=full&geometries=geojson")
        r = json.loads(_get(url))
        known[key] = ([[lat, lon] for lon, lat in r["routes"][0]["geometry"]["coordinates"]]
                      if r.get("code") == "Ok" and r.get("routes") else None)
        os.makedirs(cache, exist_ok=True)
        with open(path, "w") as f:
            json.dump(known, f)
    return [tuple(p) for p in known[key]] if known[key] else None
