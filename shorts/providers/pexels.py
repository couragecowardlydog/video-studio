"""Pexels video search + download with a per-query cache (media/pexels/<query>/)."""
import json
import os
import re
import urllib.parse
import urllib.request

UA = "StoryShorts/1.0"
API = "https://api.pexels.com/videos/search"


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:50]


def _api(query, key, orientation, per_page):
    params = urllib.parse.urlencode({"query": query, "orientation": orientation, "per_page": per_page})
    req = urllib.request.Request(f"{API}?{params}", headers={"Authorization": key, "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("videos", [])


def _pick_file(video, portrait):
    files = [f for f in video.get("video_files", []) if f.get("file_type") == "video/mp4"
             and f.get("width") and f.get("height")]
    if portrait:
        files = [f for f in files if f["height"] > f["width"] and 1280 <= f["height"] <= 2560]
        return min(files, key=lambda f: abs(f["height"] - 1920), default=None)
    # Landscape is only sharp enough for a 9:16 crop at 4K.
    files = [f for f in files if f["width"] > f["height"] and f["height"] >= 2160]
    return min(files, key=lambda f: f["height"], default=None)


def _download(url, path):
    tmp = path + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as out:
        while chunk := r.read(1 << 16):
            out.write(chunk)
    os.replace(tmp, path)


STOP = {"a", "an", "the", "of", "in", "on", "at", "and", "with", "for", "to", "while", "using", "video"}


def words(text):
    """Content words (crudely singularised) of a query or a Pexels title slug."""
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w
            for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP}


def title(video_or_url):
    url = video_or_url if isinstance(video_or_url, str) else video_or_url.get("url", "")
    return url.rstrip("/").rsplit("/", 1)[-1]


def match(query, video_or_url):
    """Share of the query's words that appear in the clip's title (0..1)."""
    q = words(query)
    return len(q & words(title(video_or_url))) / max(1, len(q))


def fetch(query, key, cache_root, count=3, min_seconds=4, max_seconds=40, log=print, exclude=()):
    """Up to `count` downloaded clips for `query` (cached), most literal title matches first.

    Both orientations are searched; candidates are ranked by how literally their title matches
    the query (Pexels' own ranking is loose), then portrait before landscape, then search rank.
    """
    folder = os.path.join(cache_root, _slug(query))
    manifest = os.path.join(folder, "manifest.json")
    if os.path.exists(manifest):
        with open(manifest) as f:
            data = json.load(f)
        if isinstance(data, dict) and data.get("v") == 2:
            return [i for i in data["items"] if os.path.exists(i["path"]) and str(i["id"]) not in exclude]

    os.makedirs(folder, exist_ok=True)
    cands = []
    for o, orientation in enumerate(("portrait", "landscape")):
        try:
            videos = _api(query, key, orientation, 15)
        except Exception as e:
            log(f"    search failed '{query}' ({orientation}): {e}")
            continue
        for rank, v in enumerate(videos):
            if not min_seconds <= v.get("duration", 0) <= max_seconds or str(v["id"]) in exclude:
                continue
            f = _pick_file(v, orientation == "portrait")
            if f:
                cands.append((-match(query, v), o, rank, v, f))
    seen, items = set(), []
    for _, _, _, v, f in sorted(cands, key=lambda c: c[:3]):
        if len(items) >= count:
            break
        if v["id"] in seen:
            continue
        seen.add(v["id"])
        path = os.path.join(folder, f"{v['id']}.mp4")
        if not os.path.exists(path):
            try:
                _download(f["link"], path)
            except Exception as e:
                log(f"    download failed {v['id']}: {e}")
                continue
        items.append({"id": v["id"], "path": path, "query": query, "url": v.get("url"),
                      "author": v.get("user", {}).get("name", "Unknown"),
                      "width": f["width"], "height": f["height"], "duration": v["duration"]})
    log(f"    '{query}': {len(items)} clip(s), best: {title(items[0]) if items else '-'}")
    with open(manifest, "w") as f:
        json.dump({"v": 2, "items": items}, f, indent=2)
    return items
