"""Pexels video search + download, cached per query (media/pexels/<query>/).

search() returns candidates with their preview frames and costs one API request (Pexels allows
200/hour); download() fetches only the clips that are actually going to be used.
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request

UA = "StoryShorts/1.0"
BROWSER_UA = "Mozilla/5.0 StoryShorts/1.0"     # images.pexels.com rejects non-browser user agents
API = "https://api.pexels.com/v1/videos/search"
SEARCH_TTL_S = 7 * 86400


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:50]


def _api(query, key, per_page):
    # No orientation filter: one request covers both; size=medium is Full HD or better.
    params = urllib.parse.urlencode({"query": query, "per_page": per_page, "size": "medium"})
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


def search(query, key, cache_root, per_page=30, min_seconds=4, max_seconds=40, log=print):
    """Usable candidates for `query` in Pexels' order: metadata and preview frames, nothing downloaded."""
    folder = os.path.join(cache_root, _slug(query))
    cache = os.path.join(folder, "search.json")
    if os.path.exists(cache) and time.time() - os.path.getmtime(cache) < SEARCH_TTL_S:
        with open(cache) as f:
            return json.load(f)
    try:
        videos = _api(query, key, per_page)
    except Exception as e:
        log(f"    search failed '{query}': {e}")
        return []
    out = []
    for v in videos:
        if not min_seconds <= v.get("duration", 0) <= max_seconds:
            continue
        portrait = v.get("height", 0) > v.get("width", 0)
        f = _pick_file(v, portrait)
        if not f:
            continue
        out.append({"id": v["id"], "query": query, "url": v.get("url"), "rank": len(out),
                    "author": v.get("user", {}).get("name", "Unknown"), "duration": v["duration"],
                    "portrait": portrait, "width": f["width"], "height": f["height"], "link": f["link"],
                    "pictures": [p["picture"] for p in v.get("video_pictures", [])]})
    os.makedirs(folder, exist_ok=True)
    with open(cache, "w") as f:
        json.dump(out, f, indent=1)
    return out


def download(cand, cache_root, log=print):
    """The candidate as a local clip item (cached), or None if the download fails."""
    folder = os.path.join(cache_root, _slug(cand["query"]))
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{cand['id']}.mp4")
    if not os.path.exists(path):
        try:
            _download(cand["link"], path)
        except Exception as e:
            log(f"    download failed {cand['id']}: {e}")
            return None
    return {k: cand[k] for k in ("id", "query", "url", "author", "width", "height", "duration")} | {"path": path}


def preview(url, cache_root):
    """A candidate's preview frame (JPEG bytes), cached."""
    path = os.path.join(cache_root, "_previews", _slug(urllib.parse.urlsplit(url).path) + ".jpg")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        with open(path, "wb") as f:
            f.write(data)
    with open(path, "rb") as f:
        return f.read()


def title_order(cands):
    """Fallback ranking when nothing can look at the clips: literal title match, portrait, search rank."""
    return sorted(cands, key=lambda c: (-match(c["query"], c), not c["portrait"], c["rank"]))
