"""One folder per run: everything a run produces lives in runs/<run_id>/.

    runs/<run_id>/
        run.json  report.md  trace.jsonl     studio manifest, report and spans (studio runs only)
        board.json                           the newsroom board: every versioned artifact the team made
        decisions.md                         the executive producer's decision log (autonomous runs)
        story.json                           the story that was rendered
        video.mp4                            the deliverable (rejected.mp4 if a QA gate failed)
        preview.mp4  contact.jpg  credits.txt  thumbnail.png
        build/                               intermediates: narration, shots, timeline, alignment

Shared caches (stock footage, clip analysis, the AI spend ledger) stay global under media/ and build/.
"""
import datetime
import os
import uuid

from .core import ROOT

RUNS_DIR = os.path.join(ROOT, "runs")
FILES = {"story": "story.json", "video": "video.mp4", "rejected": "rejected.mp4", "preview": "preview.mp4",
         "contact": "contact.jpg", "credits": "credits.txt", "thumbnail": "thumbnail.png", "build": "build"}


def new_id():
    return f"{datetime.datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"


def paths(run_dir):
    return {k: os.path.join(run_dir, v) for k, v in FILES.items()}
