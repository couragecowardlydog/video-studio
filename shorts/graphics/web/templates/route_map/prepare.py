"""Python groundwork for route_map: the map template geocodes, routes along real roads and builds the
OSM tile panel; the browser only animates the result. Same geometry and timing as `map`, so the two
are interchangeable and the fallback looks like the same graphic."""
import os
import tempfile

from shorts.graphics.generated import TEMPLATES
from shorts.graphics.web_render import CACHE


def prepare(tpl):
    m = TEMPLATES["map"]({**tpl.spec, "template": "map"}, tpl.frames, tpl.tokens)
    os.makedirs(CACHE, exist_ok=True)
    fd, base = tempfile.mkstemp(suffix=".png", dir=CACHE)
    os.close(fd)
    m.base.save(base)
    pins = [{"x": s["xy"][0], "y": s["xy"][1], "t": s["t"], "hot": s is m.hot,
             "label": tpl.items[k].get("label", "")} for k, s in enumerate(m.stops) if s["label"]]
    legs = [{"pts": [[round(x, 1), round(y, 1)] for x, y in leg], "start": a, "end": b}
            for leg, (a, b) in zip(m.legs, m.reveal)]
    return {"data": {"pins": pins, "legs": legs, "dashed": m.dashed},
            "assets": {"basemap.png": base}, "settled": None, "events": m.events, "cleanup": [base]}
