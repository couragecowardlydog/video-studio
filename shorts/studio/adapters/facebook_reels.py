"""Publishes to a Facebook Page through the Graph API.

A video of 3-90 s goes out as a Reel (the Reels API: start, upload, finish with title, description, place and
the platform's AI label). A longer vertical video is not a Reel by API rules, so it is posted as a regular Page
video with the same title/description/place instead of being cut or refused (a reel has no length cap here).

Credentials come from the environment variables named by publish.page_id_env / publish.token_env (a page, see
pages.py, names its own; the defaults are META_PAGE_ID and META_PAGE_TOKEN). The token needs pages_manage_posts.
Nothing is retried after the finish call, so a flaky network can never post the same video twice.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from .. import plugins
from ..ports import InsightsSource, Publisher, PublishResult

GRAPH = "https://graph.facebook.com"
RUPLOAD = "https://rupload.facebook.com/video-upload"
MIN_REEL_S = 3
POLLS, POLL_S = 36, 5
TRANSIENT = {500, 502, 503, 504}


class FacebookError(Exception):
    pass


def _http(url, data=None, headers=None, body=None, method=None, timeout=300):
    """One request; returns the decoded JSON. Platform errors become FacebookError with Meta's own message."""
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, headers=headers or {},
                                 method=method or ("POST" if body is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read() or b"{}").get("error", {})
        except ValueError:
            err = {}
        message = err.get("error_user_msg") or err.get("message") or e.reason
        raise FacebookError(f"HTTP {e.code} (code {err.get('code', '?')}): {message}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise FacebookError(f"Facebook unreachable: {e}") from None


def _retry(fn, tries=3):
    """Transient failures (5xx, dropped connection) are retried for steps that cannot duplicate a post."""
    for attempt in range(tries):
        try:
            return fn()
        except FacebookError as e:
            if attempt == tries - 1 or not (any(f"HTTP {c}" in str(e) for c in TRANSIENT) or "unreachable" in str(e)):
                raise
            time.sleep(2 ** attempt)


def _multipart(fields, file_field, path):
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    with open(path, "rb") as f:
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename='
                     f'"{os.path.basename(path)}"\r\nContent-Type: video/mp4\r\n\r\n'.encode() + f.read() + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), {"Content-Type": f"multipart/form-data; boundary={boundary}"}


def _graph():
    cfg = plugins.config()["publish"]
    return f"{cfg['graph_url']}/{cfg['graph_version']}"


def list_pages(user_token):
    """The Pages this user manages, each with its own Page token: [{"id", "name", "category", "token"}]."""
    out, url = [], f"{_graph()}/me/accounts?" + urllib.parse.urlencode(
        {"fields": "id,name,category,access_token", "limit": 100, "access_token": user_token})
    for _ in range(5):
        reply = _retry(lambda url=url: _http(url, timeout=20))
        out += [{"id": p["id"], "name": p.get("name", ""), "category": p.get("category", ""),
                 "token": p.get("access_token", "")} for p in reply.get("data", [])]
        url = (reply.get("paging") or {}).get("next")
        if not url:
            break
    return out


def verify(page_id, token):
    """The Page's name when `token` really is a token for page `page_id`; FacebookError otherwise."""
    info = _http(f"{_graph()}/{page_id}?" + urllib.parse.urlencode({"fields": "id,name", "access_token": token}),
                 timeout=20)
    if str(info.get("id")) != str(page_id):
        raise FacebookError("that token belongs to a different Page")
    return info.get("name", "")


class FacebookInsights(InsightsSource):
    """Reads `video_insights` for one of our Reels with the active page's token (read-only, GET only).
    Only the metrics performance.py understands come back; the token never leaves this class."""
    name = "facebook_reels"

    def fetch(self, post_id):
        from ..performance import ALIASES
        post_id = str(post_id or "")
        if not post_id.isdigit():
            raise FacebookError("a post id is digits only")
        cfg = plugins.config()["publish"]
        token = os.environ.get(cfg["token_env"], "")
        if not token:
            raise FacebookError(f"{cfg['token_env']} missing: this page is not connected to Facebook")
        url = f"{_graph()}/{post_id}/video_insights?" + urllib.parse.urlencode({"access_token": token})
        reply = _retry(lambda: _http(url, timeout=20))
        allowed = {name for names in ALIASES.values() for name in names}
        return {"data": [{"name": row["name"], "values": row.get("values") or []}
                         for row in reply.get("data", []) if row.get("name") in allowed]}


class FacebookReels(Publisher):
    name = "facebook_reels"

    def _keys(self):
        cfg = plugins.config()["publish"]
        return os.environ.get(cfg["page_id_env"], ""), os.environ.get(cfg["token_env"], "")

    @property
    def _graph(self):
        return _graph()

    def preflight(self):
        page, token = self._keys()
        names = plugins.config()["publish"]
        missing = [names[k] for k, v in (("page_id_env", page), ("token_env", token)) if not v]
        if missing:
            return {"problems": [f"{', '.join(missing)} missing (.env): the video cannot be posted"], "warnings": []}
        try:
            info = _http(f"{self._graph}/{page}?" + urllib.parse.urlencode({"fields": "name", "access_token": token}),
                         timeout=20)
        except FacebookError as e:
            return {"problems": [f"the Page token is not accepted: {e}"], "warnings": []}
        return {"problems": [], "warnings": [], "page": info.get("name")}

    def publish(self, video_path, meta, draft=False):
        page, token = self._keys()
        if not (page and token):
            names = plugins.config()["publish"]
            return PublishResult(False, "skipped", detail=f"{names['page_id_env']} / {names['token_env']} missing (.env)")
        if not os.path.exists(video_path):
            return PublishResult(False, "failed", detail=f"video not found: {video_path}")
        limit = plugins.config()["publish"]["max_reel_s"]
        seconds = meta.get("duration_s") or 0
        try:
            if seconds and not MIN_REEL_S <= seconds <= limit:
                return self._video(page, token, video_path, meta, draft)
            return self._reel(page, token, video_path, meta, draft)
        except FacebookError as e:
            return PublishResult(False, "failed", detail=str(e))

    # -- Reels API ----------------------------------------------------------------------------------------
    def _reel(self, page, token, video_path, meta, draft):
        start = _retry(lambda: _http(f"{self._graph}/{page}/video_reels",
                                     {"upload_phase": "start", "access_token": token}))
        video_id = start["video_id"]
        size = os.path.getsize(video_path)
        with open(video_path, "rb") as f:
            payload = f.read()
        sent = _retry(lambda: _http(start["upload_url"], headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)}, body=payload))
        if not sent.get("success", True):
            raise FacebookError(f"upload was not accepted: {sent}")
        fields = {"upload_phase": "finish", "video_id": video_id, "access_token": token,
                  "video_state": "DRAFT" if draft else "PUBLISHED", "description": meta["description"],
                  "title": meta["title"], "is_ai_generated": "true" if meta.get("ai_disclosure") else "false"}
        if meta.get("place"):
            fields["place"] = meta["place"]
        done = _http(f"{self._graph}/{page}/video_reels", fields)      # never retried: it would post twice
        if not done.get("success"):
            raise FacebookError(f"publish was not accepted: {done}")
        state = self._wait(video_id, token, draft)
        return PublishResult(state["ok"], "draft" if draft and state["ok"] else ("published" if state["ok"] else "failed"),
                             post_id=video_id, url=f"https://www.facebook.com/reel/{video_id}", format="reel",
                             detail=state["detail"])

    def _wait(self, video_id, token, draft):
        """Poll until Facebook has processed and published (or refused) the upload."""
        status = {}
        for _ in range(POLLS):
            status = _http(f"{self._graph}/{video_id}?" + urllib.parse.urlencode(
                {"fields": "status", "access_token": token})).get("status", {})
            for phase in ("processing_phase", "publishing_phase"):
                if (status.get(phase) or {}).get("status") == "error":
                    return {"ok": False, "detail": f"{phase} failed: {(status[phase].get('error') or {}).get('message', status[phase])}"}
            publishing = status.get("publishing_phase") or {}
            if publishing.get("status") == "complete" and (draft or publishing.get("publish_status") == "published"):
                return {"ok": True, "detail": ""}
            time.sleep(POLL_S)
        return {"ok": True, "detail": "accepted; Facebook was still processing it when we stopped waiting"}

    # -- a longer vertical video, posted as a regular Page video ------------------------------------------
    def _video(self, page, token, video_path, meta, draft):
        fields = {"access_token": token, "title": meta["title"], "description": meta["description"],
                  "published": "false" if draft else "true"}
        if meta.get("place"):
            fields["place"] = meta["place"]
        body, headers = _multipart(fields, "source", video_path)
        done = _http(f"{self._graph}/{page}/videos", headers=headers, body=body)
        video_id = done.get("id")
        if not video_id:
            raise FacebookError(f"publish was not accepted: {done}")
        return PublishResult(True, "draft" if draft else "published", post_id=video_id,
                             url=f"https://www.facebook.com/{page}/videos/{video_id}", format="video",
                             detail=f"{meta.get('duration_s'):.0f}s is past the {plugins.config()['publish']['max_reel_s']}s "
                                    "Reels limit, so it was posted as a Page video")
