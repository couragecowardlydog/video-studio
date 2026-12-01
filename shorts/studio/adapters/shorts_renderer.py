"""Renders through the existing `python -m shorts` pipeline in a subprocess (isolates sys.exit)."""
import os
import shutil
import subprocess
import sys

from ... import runs, telemetry
from ...core import ROOT
from ..ports import Renderer, RenderResult


class ShortsPipelineRenderer(Renderer):
    name = "shorts_pipeline"

    def preflight(self):
        problems = [f"{k} missing (.env): no stock footage" for k in ("PEXELS_API_KEY",) if not os.environ.get(k)]
        problems += [f"{tool} is not installed" for tool in ("ffmpeg", "ffprobe") if not shutil.which(tool)]
        warnings = [] if os.environ.get("FREESOUND_API_KEY") else [
            "FREESOUND_API_KEY missing (.env): the video will have no music bed or sound effects"]
        return {"problems": problems, "warnings": warnings}

    def render(self, story_path, run_dir):
        files = runs.paths(run_dir)
        r = subprocess.run([sys.executable, "-m", "shorts", story_path, "--run-dir", run_dir], cwd=ROOT,
                           env=telemetry.child_env(), capture_output=True, text=True,
                           timeout=self.options.get("timeout", 1800))
        video = files["video"]
        log = (r.stdout + "\n" + r.stderr)[-8000:]
        return RenderResult(ok=r.returncode == 0 and os.path.exists(video), video_path=video,
                            build_dir=files["build"], log=log)
