"""Freesound search + download (token auth, CC0 only), cached like pexels.py.

Downloads the high-quality MP3 preview (~128 kbps), which only needs an API key.
Original files would need OAuth2, which this pipeline deliberately avoids.
"""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

API = "https://freesound.org/apiv2"
FIELDS = "id,name,username,license,duration,url,previews,num_downloads,avg_rating"
CC0 = 'license:"Creative Commons 0"'


def _get(url, key):
    req = urllib.request.Request(url, headers={"Authorization": f"Token {key}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def _download(s, key, folder):
    path = os.path.join(folder, f"{s['id']}.mp3")
    if not os.path.exists(path):
        data = _get(s["previews"]["preview-hq-mp3"], key)
        open(path + ".part", "wb").write(data)
        os.replace(path + ".part", path)
    return {"id": s["id"], "path": path, "name": s["name"], "author": s["username"],
            "url": s["url"], "license": s["license"], "duration": s["duration"]}


def fetch(query, key, cache_root, count=3, min_seconds=0.0, max_seconds=600.0, log=print):
    """Top `count` CC0 sounds for `query` (most downloaded first). Cached per query."""
    folder = os.path.join(cache_root, _slug(query))
    manifest = os.path.join(folder, "manifest.json")
    cached, fits = [], []
    if os.path.exists(manifest):
        cached = [i for i in json.load(open(manifest)) if os.path.exists(i["path"])]
        # The cache is per query, so a hit must also satisfy this call's duration window.
        fits = [i for i in cached if min_seconds <= i.get("duration", 0) <= max_seconds]
        if len(fits) >= count:
            return fits[:count]
    os.makedirs(folder, exist_ok=True)
    try:
        items = _search(query, key, folder, count, min_seconds, max_seconds)
    except (urllib.error.URLError, OSError) as e:
        # Freesound down or refusing us (403/429): fall back to what this query already cached.
        if fits:
            log(f"    freesound unreachable ({e}); using {len(fits[:count])} cached sound(s) for '{query}'")
            return fits[:count]
        raise SystemExit(f"Freesound unreachable ({e}) and nothing cached for '{query}'") from e
    seen = {i["id"] for i in items}
    json.dump(items + [i for i in cached if i["id"] not in seen], open(manifest, "w"), indent=1)
    log(f"    freesound '{query}': {len(items)} sound(s)")
    return items


def _search(query, key, folder, count, min_seconds, max_seconds):
    params = {"query": query, "filter": f"{CC0} duration:[{min_seconds} TO {max_seconds}]",
              "fields": FIELDS, "page_size": max(count, 5), "sort": "downloads_desc"}
    results = json.loads(_get(f"{API}/search/?{urllib.parse.urlencode(params)}", key))["results"]
    return [_download(s, key, folder) for s in results[:count]]


def by_id(sound_id, key, cache_root):
    """A specific (pinned) sound; refuses anything that is not CC0."""
    folder = os.path.join(cache_root, "ids")
    meta = os.path.join(folder, f"{sound_id}.json")
    if os.path.exists(meta):
        return json.load(open(meta))
    os.makedirs(folder, exist_ok=True)
    try:
        s = json.loads(_get(f"{API}/sounds/{sound_id}/?fields={FIELDS}", key))
    except (urllib.error.URLError, OSError) as e:
        raise SystemExit(f"Freesound unreachable ({e}); pinned sound {sound_id} is not cached") from e
    if "publicdomain/zero" not in s["license"]:
        raise SystemExit(f"Freesound {sound_id} is not CC0 ({s['license']}); pick another sound.")
    item = _download(s, key, folder)
    json.dump(item, open(meta, "w"), indent=1)
    return item
