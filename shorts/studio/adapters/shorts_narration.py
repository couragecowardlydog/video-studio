"""Records the voice track in-process with the renderer's own narration code (TTS, alignment, pickups).

The take is cached in the run's build folder by request content, so the renderer reuses this exact
take instead of paying for a second one.
"""
import contextlib
import io
import os

from ..ports import Narrator, VoiceTrack


class ShortsNarration(Narrator):
    name = "shorts_narration"

    def record(self, story, build_dir):
        from ... import cli
        os.makedirs(build_dir, exist_ok=True)
        story = {**story, "beats": [{**b, "index": i} for i, b in enumerate(story["beats"])]}
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                path, vo = cli.narrate(story, build_dir)
        except SystemExit as e:
            return VoiceTrack(ok=False, log=f"{out.getvalue()}\n{e}"[-3000:])
        if vo is None:
            return VoiceTrack(ok=False, log=out.getvalue()[-3000:])
        return VoiceTrack(ok=True, audio_path=path, onsets=vo["onsets"], lines=vo["lines"],
                          speech_end=vo["speech_end"], log=out.getvalue()[-3000:])
