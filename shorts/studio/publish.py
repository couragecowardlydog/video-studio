"""Publishing a delivered video: the post's metadata and the hand-off to the platform adapter.

The publicist agent (team/publicist.py) drafts the title, description lines, hashtags and place from the verified
script and dossier. Code then makes the post safe and consistent: no number that is not in the facts, no
reach-bait tags, a bounded hashtag set that always carries the channel tag, the sources named, and the place
tag resolved to the platform's place id when one is configured. Publishing never changes whether a video was
delivered: a failure is recorded on the run and can be retried with `python -m shorts.studio publish <run_id>`.
"""
import datetime
import os
import re
import urllib.parse

from . import plugins
from .team.publicist import Publicist

REACH_BAIT = {"fyp", "foryou", "foryoupage", "viral", "trending", "follow", "followme", "like4like", "explore",
              "explorepage", "reels", "reel", "facebookreels", "instagood"}
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
MAX_TITLE, MAX_LINE, MAX_DESCRIPTION = 90, 220, 1800


def _numbers(text):
    return {n.replace(",", "").rstrip(".") for n in NUMBER.findall(text or "")}


def _trim(text, limit):
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:- ") + "…"


def hashtag(raw):
    """'Los Angeles' -> 'LosAngeles'; anything that is not a letter or digit is dropped."""
    words = re.findall(r"[A-Za-z0-9]+", str(raw or ""))
    return "".join(w if w[:1].isupper() or w.isdigit() else w.capitalize() for w in words)


def hashtags(raw, limit, channel):
    out, seen = [], set()
    for tag in [hashtag(t) for t in raw]:
        if tag and tag.lower() not in REACH_BAIT and tag.lower() not in seen and len(tag) <= 30:
            seen.add(tag.lower())
            out.append(tag)
    out = out[:max(limit - 1, 0)]
    if channel and channel.lower() not in seen:
        out.append(channel)
    return out


def domains(research, limit):
    """Where the facts come from, as a viewer would recognise it (reuters.com), most-used source first."""
    seen = []
    urls = [f.get("url") for f in (research.get("dossier") or {}).get("facts", [])] + \
           [s.get("url") for s in research.get("sources", [])]
    for url in urls:
        host = urllib.parse.urlsplit(url or "").netloc.lower().removeprefix("www.")
        if host and host not in seen:
            seen.append(host)
    return seen[:limit]


def resolve_place(name, places):
    """The platform's place id for `name` from the configured map (exact, then by containment), else ''."""
    key = " ".join(re.findall(r"[a-z0-9]+", str(name or "").lower()))
    table = {" ".join(re.findall(r"[a-z0-9]+", k.lower())): v for k, v in (places or {}).items()}
    if key in table:
        return table[key]
    return next((v for k, v in table.items() if k and (k in key or key in k) and key), "")


def context(room):
    brief, script = room.board.get("brief"), room.board.get("script")["draft"]
    research = room.board.get("research") or {}
    host = room.m.get("host") or {}
    facts = [{k: f.get(k) for k in ("id", "claim", "figure", "source", "date")}
             for f in (research.get("dossier") or {}).get("facts", [])]
    return {"channel": host.get("channel") or plugins.config()["channel"], "region": room.m.get("region"),
            "archetype": brief["archetype"], "topic": brief["topic"], "angle": brief.get("angle"),
            "audience_value": brief.get("audience_value"), "script_title": script["title"],
            "narration": [b.get("vo", "") for b in script["beats"]], "facts": facts}


def compose(raw, ctx, research, cfg):
    """The post, from the publicist's draft. Returns the metadata the platform adapter publishes."""
    allowed = _numbers(" ".join([ctx["script_title"], *ctx["narration"]] +
                                [f"{f['claim']} {f.get('figure') or ''}" for f in ctx["facts"]]))
    sound = lambda text: _numbers(text) <= allowed  # noqa: E731
    dropped = []
    title = _trim(raw.get("title"), MAX_TITLE)
    if not title or not sound(title):
        dropped.append(f"title: {title}")
        title = _trim(ctx["script_title"], MAX_TITLE)
    lines, question = [], ""
    for line in [*raw.get("lines", []), raw.get("question", "")]:
        line = _trim(line, MAX_LINE)
        if not line:
            continue
        if not sound(line):
            dropped.append(line)
        elif line == _trim(raw.get("question", ""), MAX_LINE):
            question = line
        else:
            lines.append(line)
    tags = hashtags(raw.get("hashtags", []), cfg["max_hashtags"], cfg["channel_hashtag"])
    names = domains(research, cfg["sources_in_description"])
    body = "\n\n".join(x for x in ["\n".join(lines), question, "Sources: " + ", ".join(names) if names else "",
                                    " ".join(f"#{t}" for t in tags)] if x)
    place_name = str(raw.get("place") or "").strip()
    return {"title": title, "description": body[:MAX_DESCRIPTION], "hashtags": tags, "place_name": place_name,
            "place": resolve_place(place_name, cfg["places"]) if place_name else "",
            "ai_disclosure": bool(cfg["ai_disclosure"]), "dropped": dropped}


def run(room, draft=None, force=False, dry_run=False):
    """Publish room's delivered video. Returns the record stored on the run (never raises)."""
    m, cfg = room.m, plugins.config()["publish"]
    record = m.get("publish") or {}
    if not cfg["enabled"]:
        return {"status": "disabled"}
    if record.get("status") in ("published", "draft") and not force and not dry_run:
        return record
    video = m.get("video")
    if not room.render_on or not video or not os.path.exists(video) or m.get("status") not in ("delivered", "running"):
        return {"status": "skipped", "detail": "there is no delivered video to post"}
    publisher = plugins.get("publisher")
    check = publisher.preflight()
    if check["problems"] and not dry_run:
        record = {"status": "skipped", "detail": "; ".join(check["problems"])}
        m["publish"] = record
        room.log(f"    publish skipped: {record['detail']}")
        return record
    meta = {}
    try:
        with room.tracer.span("stage.publish") as span:
            ctx = context(room)
            raw = Publicist().run(room.tracer, ctx)
            meta = compose(raw, ctx, room.board.get("research") or {}, cfg)
            meta["duration_s"] = (m.get("media") or {}).get("duration_s")
            draft = (cfg["mode"] != "PUBLISHED") if draft is None else draft
            if dry_run:
                span.set(dry_run=True)
                return {"status": "dry_run", **{k: meta[k] for k in ("title", "description", "hashtags", "place_name", "place")}}
            result = publisher.publish(video, meta, draft=draft)
            span.set(status=result.status, format=result.format)
    except Exception as e:  # noqa: BLE001 - posting never changes whether the video was delivered
        record = {"status": "failed", "detail": f"{type(e).__name__}: {e}"[:300]}
    else:
        record = {"status": result.status if result.ok else "failed", "url": result.url, "post_id": result.post_id,
                  "format": result.format, "detail": result.detail}
    record.update({k: meta.get(k) for k in ("title", "description", "hashtags", "place_name", "place",
                                            "ai_disclosure", "dropped") if k in meta},
                  at=datetime.datetime.now().isoformat(timespec="seconds"), platform=publisher.name)
    m["publish"] = record
    if record["status"] in ("published", "draft"):
        room.board.put("publish", record, f"{record['status']}: {record.get('url')}")
        room.log(f"    {record['status']}: {record.get('url')}")
    else:
        m["notes"].append(f"publish {record['status']}: {record.get('detail')}")
        room.log(f"    publish {record['status']}: {record.get('detail')}")
    return record
