"""Renders through the existing `python -m shorts` pipeline in a subprocess (isolates sys.exit)."""
import os
import subprocess
import sys

from ... import telemetry
from ...core import ROOT
from ..ports import Renderer, RenderResult


class ShortsPipelineRenderer(Renderer):
    name = "shorts_pipeline"

    def render(self, story_path, out_dir):
        name = os.path.splitext(os.path.basename(story_path))[0]
        r = subprocess.run([sys.executable, "-m", "shorts", story_path, "--out-dir", out_dir], cwd=ROOT,
                           env=telemetry.child_env(), capture_output=True, text=True,
                           timeout=self.options.get("timeout", 1800))
        video = os.path.join(out_dir, f"{name}.mp4")
        log = (r.stdout + "\n" + r.stderr)[-8000:]
        return RenderResult(ok=r.returncode == 0 and os.path.exists(video), video_path=video,
                            build_dir=os.path.join(ROOT, "build", name), log=log)
