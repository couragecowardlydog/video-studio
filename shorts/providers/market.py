"""Daily closing prices from Yahoo Finance's public chart endpoint (no key needed), cached per day."""
import datetime as dt
import json
import os
import urllib.request

API = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={range}&interval=1d"


def series(symbol, cache_root, range_="1y", log=print):
    """[(iso_date, close), ...] (split-adjusted), cached for the current day."""
    os.makedirs(cache_root, exist_ok=True)
    today = dt.date.today().isoformat()
    path = os.path.join(cache_root, f"{symbol}_{range_}_{today}.json")
    if os.path.exists(path):
        return [tuple(p) for p in json.load(open(path))]
    req = urllib.request.Request(API.format(symbol=symbol, range=range_), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.load(r)["chart"]["result"][0]
    closes = res["indicators"]["quote"][0]["close"]
    pts = [(dt.datetime.fromtimestamp(t, dt.UTC).date().isoformat(), round(c, 4))
           for t, c in zip(res["timestamp"], closes) if c is not None]
    json.dump(pts, open(path, "w"))
    log(f"    yahoo {symbol} {range_}: {len(pts)} days ({pts[0][0]} .. {pts[-1][0]})")
    return pts


def resolve(pts, ref):
    """Index of a reference: 'first', 'last', 'peak', 'low', or an ISO date (nearest trading day on/before)."""
    if ref == "first":
        return 0
    if ref == "last":
        return len(pts) - 1
    if ref in ("peak", "low"):
        vals = [p[1] for p in pts]
        return vals.index(max(vals) if ref == "peak" else min(vals))
    idx = [i for i, p in enumerate(pts) if p[0] <= ref]
    if not idx:
        raise SystemExit(f"Date {ref} is before the data starts ({pts[0][0]})")
    return idx[-1]
