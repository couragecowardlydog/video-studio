"""The studio dashboard: run every Facebook page from a browser.

    python -m shorts.studio serve            # http://127.0.0.1:8765

A thin layer over the functions the command line uses (pages, memory, inbox, scheduler, settings). A run is the CLI
in a child process, so the dashboard shows exactly what `python -m shorts.studio` would do and a crashed run can
never take it down. While it is open, autopilot starts each page's scheduled runs. Local use only: it binds to the
loopback interface and refuses requests whose Host or Origin is not this server.
"""
import datetime
import http.server
import json
import mimetypes
import os
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid

from .. import ai
from ..core import ROOT
from . import audience, inbox, insights, memory, pages, playbook, plugins, scheduler, settings
from .adapters import facebook_reels as facebook

HTML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "console.html")
RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")
SERVED = {"video.mp4", "rejected.mp4", "preview.mp4", "thumbnail.png", "contact.jpg"}
MODES = settings.MODES
LOG_TAIL = 4000
TICK_S = 30
INSIGHTS_EVERY = datetime.timedelta(minutes=15)
INSIGHTS = {"last": None}
ACTIONS = {"approve": ["approve"], "retry": ["resume"], "continue": ["resume", "--continue"],
           "publish": ["publish"], "draft": ["publish", "--draft"], "preview-post": ["publish", "--dry-run"]}


def _alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


class Jobs:
    """Child processes running the studio CLI, remembered on disk so a restarted dashboard still knows about them.
    One live job per page, so a page can never be double-spent."""

    def __init__(self):
        self._procs, self._lock = {}, threading.Lock()

    @staticmethod
    def _dir():
        return os.path.join(plugins.path(plugins.config()["runs_dir"]), ".jobs")

    def _records(self):
        root, out = self._dir(), []
        for name in sorted(os.listdir(root)) if os.path.isdir(root) else []:
            if name.endswith(".json"):
                try:
                    out.append(plugins.read_json(os.path.join(root, name)))
                except ValueError:
                    continue
        return out

    def _status(self, job):
        proc = self._procs.get(job["id"])
        if proc is not None:
            code = proc.poll()
            return "running" if code is None else ("done" if code == 0 else f"exit {code}")
        return "running" if _alive(job["pid"]) else "finished"

    def running_pages(self):
        return {j["page"] for j in self._records() if j["page"] and self._status(j) == "running"}

    def start(self, label, args, page=None):
        with self._lock:
            if page and page in self.running_pages():
                raise ValueError(f"page '{page}' already has a job running")
            os.makedirs(self._dir(), exist_ok=True)
            job_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
            log_path = os.path.join(self._dir(), f"{job_id}.log")
            with open(log_path, "wb") as log:
                proc = subprocess.Popen([sys.executable, "-m", "shorts.studio", *args], cwd=ROOT, stdout=log,
                                        stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            job = {"id": job_id, "label": label, "page": page, "pid": proc.pid, "log": log_path,
                   "started": time.strftime("%H:%M:%S")}
            with open(os.path.join(self._dir(), f"{job_id}.json"), "w") as f:
                json.dump(job, f)
            self._procs[job_id] = proc
            return job

    def view(self, limit=10):
        out = []
        for j in reversed(self._records()[-limit:]):
            try:
                with open(j["log"], "rb") as f:
                    f.seek(0, os.SEEK_END)
                    f.seek(max(0, f.tell() - LOG_TAIL))
                    tail = f.read().decode("utf-8", "replace")
            except OSError:
                tail = ""
            out.append({"id": j["id"], "label": j["label"], "page": j["page"], "started": j["started"],
                        "status": self._status(j), "log": tail})
        return out


JOBS = Jobs()


def start_run(slug, topic=None, mode=None, render=True):
    page = pages.load(slug)
    mode = mode or plugins.config()["orchestration"]
    if mode not in MODES:
        raise ValueError(f"mode is one of {', '.join(MODES)}")
    args = ["run", "--page", slug, "--mode", mode]
    topic = " ".join(str(topic or "").split())[:200]
    if topic:
        args += ["--topic", topic]
    if not render:
        args.append("--no-render")
    return JOBS.start(f"run {page['name']}" + (f": {topic}" if topic else ""), args, slug)


def autopilot_tick(now=None):
    """One autopilot pass: start the runs whose scheduled time has come, within today's budget."""
    return scheduler.tick(now or datetime.datetime.now(), lambda slug, topic: start_run(slug, topic)["id"],
                          running=JOBS.running_pages(), spent=ai.registry.spent_today(),
                          budget=ai.registry._config()["daily_budget_usd"])


def _autopilot_loop():
    while True:
        time.sleep(TICK_S)
        try:
            autopilot_tick()
        except Exception as e:  # noqa: BLE001 - the loop must outlive one bad pass
            print(f"autopilot: {type(e).__name__}: {e}", flush=True)
        try:
            insights_tick(datetime.datetime.now())
        except Exception as e:  # noqa: BLE001
            print(f"insights: {type(e).__name__}: {e}", flush=True)


def insights_tick(now):
    """Read published posts back from Facebook (insights.sync) at most once every INSIGHTS_EVERY."""
    if not plugins.config()["insights"]["sync"]:
        return None
    if INSIGHTS["last"] and now - INSIGHTS["last"] < INSIGHTS_EVERY:
        return None
    INSIGHTS["last"] = now
    out = insights.sync(now=now, log=lambda *_: None)
    out["reviews"] = len(audience.review_matured(out.get("matured") or [], log=lambda *_: None))
    return out


def _stored(slug):
    return {k: v for k, v in pages.load(slug).items() if k not in ("slug", "facebook_page")}


def _summary(slug):
    runs = [r for r in memory.runs() if r.get("page") == slug]
    last = runs[-1] if runs else None
    delivered = [r for r in runs if r["status"] == "delivered"]
    cost = sum(r.get("cost_usd") or 0 for r in runs)
    return {"runs": len(runs), "delivered": len(delivered), "cost_usd": round(cost, 4),
            "usd_per_video": round(cost / len(delivered), 4) if delivered else None,
            "last": {"run_id": last["run_id"], "status": last["status"], "topic": last.get("topic"),
                     "at": last.get("at")} if last else None}


def state():
    now, st = datetime.datetime.now(), scheduler.state()
    running = JOBS.running_pages()
    listed = [{**p, "credentials": pages.credentials(p), "stats": _summary(p["slug"]), "running": p["slug"] in running,
               "next_slot": scheduler.next_slot(p, now)} for p in pages.all_pages()]
    legacy = [r for r in memory.runs() if not r.get("page")]
    return {"pages": listed, "archetypes": playbook.archetypes(), "personas": list(pages.PERSONAS), "modes": list(MODES),
            "default_region": plugins.config()["region"],
            "settings": settings.get(),
            "autopilot": {"on": st["autopilot"], "log": st["log"][-15:]},
            "inbox": inbox.build(pages.all_pages(), memory.folders(80), now, st["dismissed"]),
            "legacy": {"runs": len(legacy), "cost_usd": round(sum(r.get("cost_usd") or 0 for r in legacy), 4)},
            "jobs": JOBS.view()}


def run_detail(run_id):
    m = memory.manifest(run_id)
    if m is None:
        return None
    folder = memory.run_dir(run_id)
    files = [f for f in sorted(SERVED) if os.path.exists(os.path.join(folder, f))]

    def text(name):
        path = os.path.join(folder, name)
        if not os.path.exists(path):
            return ""
        with open(path) as f:
            return f.read()
    brief, host = m.get("brief") or {}, m.get("host") or {}
    return {"run_id": run_id, "page": m.get("page"), "status": m.get("status"), "reason": m.get("reason"),
            "topic": brief.get("topic"), "angle": brief.get("angle"), "archetype": brief.get("archetype"),
            "host": host.get("name"), "cost_usd": m.get("cost_usd"), "publish": m.get("publish"),
            "orchestration": m.get("orchestration"), "files": files, "script": text("script.md"),
            "report": text("report.md"), "andon": (m.get("lean") or {}).get("andon") or []}


def _action_args(action, run_id, body):
    if action == "reject":
        note = " ".join(str(body.get("note") or "").split())[:500]
        if not note:
            raise ValueError("say what the rewrite must change")
        return ["reject", run_id, "--note", note]
    head, *rest = ACTIONS[action]
    return [head, run_id, *rest]


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "StudioConsole"

    def log_message(self, *_):
        pass

    # -- plumbing ---------------------------------------------------------------------------------------
    def _send(self, code, body, kind="application/json", headers=None):
        data = body if isinstance(body, bytes) else json.dumps(body, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)
        return True

    def _error(self, code, message):
        return self._send(code, {"error": message})

    def _local(self):
        """Only this server itself may talk to it: a web page elsewhere cannot drive it through the browser."""
        host = self.headers.get("Host", "")
        port = self.server.server_address[1]
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin in (f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def _body(self):
        if self.command in ("POST", "PUT") and "application/json" not in self.headers.get("Content-Type", ""):
            raise ValueError("send JSON")
        n = int(self.headers.get("Content-Length") or 0)
        if n > 100_000:
            raise ValueError("request too large")
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def _route(self):
        if not self._local():
            return self._error(403, "forbidden")
        url = urllib.parse.urlsplit(self.path)
        parts = [urllib.parse.unquote(p) for p in url.path.strip("/").split("/")]
        query = urllib.parse.parse_qs(url.query)
        try:
            body = self._body() if self.command not in ("GET", "HEAD") else {}
            handled = self._dispatch(parts, query, body)
        except (pages.PageError, facebook.FacebookError, ValueError) as e:
            return self._error(400, str(e))
        except Exception as e:  # noqa: BLE001 - a broken request must answer, not hang the browser
            return self._error(500, f"{type(e).__name__}: {e}")
        if not handled:
            self._error(404, "not found")

    do_GET = do_HEAD = do_POST = do_PUT = do_DELETE = _route

    # -- routes -----------------------------------------------------------------------------------------
    def _dispatch(self, parts, query, body):
        method = self.command in ("GET", "HEAD") and "GET" or self.command
        if method == "GET" and parts == [""]:
            with open(HTML, "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8", {"Cache-Control": "no-store"})
        if parts[0] == "files" and method == "GET" and len(parts) == 3:
            return self._file(parts[1], parts[2])
        if parts[0] != "api":
            return None
        route = parts[1:]
        if route == ["state"] and method == "GET":
            return self._send(200, state())
        if route == ["runs"] and method == "GET":
            return self._runs(query)
        if route == ["runs"] and method == "POST":
            job = start_run(str(body.get("page", "")), body.get("topic"), body.get("mode"), body.get("render", True))
            return self._send(202, {"job": job["id"]})
        if route == ["runs", "all"] and method == "POST":
            return self._run_all()
        if len(route) == 2 and route[0] == "runs" and method == "GET":
            detail = run_detail(self._run_id(route[1]))
            return self._send(200, detail) if detail else self._error(404, "no such run")
        if len(route) == 3 and route[0] == "runs" and method == "POST":
            return self._run_action(self._run_id(route[1]), route[2], body)
        if route[:1] == ["pages"]:
            return self._pages(route[1:], method, body)
        if route == ["facebook", "accounts"] and method == "POST":
            listed = facebook.list_pages(self._user_token(body))
            return self._send(200, [{k: p[k] for k in ("id", "name", "category")} for p in listed])
        if route == ["settings"] and method == "PUT":
            return self._send(200, settings.save(body))
        if route == ["autopilot"] and method == "POST":
            scheduler.set_autopilot(bool(body.get("on")))
            return self._send(200, {"autopilot": scheduler.state()["autopilot"]})
        return None

    def _runs(self, query):
        slug = (query.get("page") or [""])[0]
        rows = memory.folders(60, slug) if slug and slug != "_none" else memory.folders(60)
        if slug == "_none":
            rows = [r for r in rows if not r["page"]]
        return self._send(200, [{k: v for k, v in r.items() if k != "video"} | {"has_video": bool(r["video"])}
                                for r in rows])

    def _run_all(self):
        started, skipped = [], []
        for p in pages.all_pages():
            if p["paused"] or p["slug"] in JOBS.running_pages():
                skipped.append(p["slug"])
            else:
                start_run(p["slug"])
                started.append(p["slug"])
        return self._send(202, {"started": started, "skipped": skipped})

    def _run_action(self, run_id, action, body):
        if action == "dismiss":
            scheduler.dismiss(run_id)
            return self._send(200, {})
        if action != "reject" and action not in ACTIONS:
            return None
        manifest = memory.manifest(run_id)
        if manifest is None:
            raise ValueError("no such run")
        job = JOBS.start(f"{action} {run_id}", _action_args(action, run_id, body), manifest.get("page"))
        return self._send(202, {"job": job["id"]})

    def _pages(self, route, method, body):
        if not route and method == "POST":
            return self._send(201, pages.save(str(body.get("slug", "")), {k: v for k, v in body.items() if k != "slug"},
                                              create=True))
        if len(route) == 1 and method == "PUT":
            return self._send(200, pages.save(route[0], {**_stored(route[0]), **body}))
        if len(route) == 1 and method == "DELETE":
            if route[0] in JOBS.running_pages():
                raise ValueError(f"page '{route[0]}' has a job running")
            pages.remove(route[0])
            return self._send(200, {"removed": route[0]})
        if len(route) == 2 and route[1] == "connect" and method == "POST":
            return self._send(200, self._connect(route[0], body))
        if len(route) == 2 and route[1] == "disconnect" and method == "POST":
            return self._send(200, pages.disconnect(route[0]))
        return None

    @staticmethod
    def _user_token(body):
        token = body.get("token") or os.environ.get("META_USER_TOKEN")
        if not token:
            raise ValueError("no Facebook user token: paste one, or set META_USER_TOKEN in .env")
        return token

    def _connect(self, slug, body):
        pages.load(slug)
        fb_id = str(body.get("facebook_page_id") or "")
        if not fb_id:
            raise ValueError("choose a Facebook Page")
        if body.get("page_token"):
            token = body["page_token"]
        else:
            match = next((p for p in facebook.list_pages(self._user_token(body)) if p["id"] == fb_id), None)
            if not match or not match["token"]:
                raise ValueError("that Page is not managed by this Facebook user")
            token = match["token"]
        name = facebook.verify(fb_id, token)
        return pages.connect(slug, fb_id, token, name)

    @staticmethod
    def _run_id(value):
        if not RUN_ID.match(value) or ".." in value:
            raise ValueError("bad run id")
        return value

    def _file(self, run_id, name):
        run_id = self._run_id(run_id)
        path = os.path.join(memory.run_dir(run_id), name)
        if name not in SERVED or not os.path.isfile(path):
            return self._error(404, "not found")
        size = os.path.getsize(path)
        start, end, code = 0, size - 1, 200
        match = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", ""))
        if match and (match[1] or match[2]):
            if match[1]:
                start, end = int(match[1]), min(int(match[2] or end), size - 1)
            else:
                start = max(0, size - int(match[2]))
            if start > end:
                return self._send(416, b"", headers={"Content-Range": f"bytes */{size}"})
            code = 206
        with open(path, "rb") as f:
            f.seek(start)
            data = f.read(end - start + 1)
        headers = {"Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{end}/{size}"} if code == 206 else \
            {"Accept-Ranges": "bytes"}
        return self._send(code, data, mimetypes.guess_type(name)[0] or "application/octet-stream", headers)


def serve(port=8765, log=print):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=_autopilot_loop, daemon=True).start()
    log(f"Studio dashboard: http://127.0.0.1:{server.server_address[1]}  (Ctrl-C to stop; runs started here keep going)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
