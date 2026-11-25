"""Measures a rendered file with ffprobe/ffmpeg: streams, loudness, silence and black frames."""
import json
import os
import re
import subprocess

from ..ports import MediaProbe, MediaReport


def _ff(args):
    return subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", *args, "-f", "null", "-"],
                          capture_output=True, text=True).stderr


def _covered(log, start_key, end_key, duration):
    """Sum of [start, end] intervals reported by silencedetect/blackdetect."""
    total, start = 0.0, None
    for k, v in re.findall(rf"({start_key}|{end_key})[:=]\s*(-?[\d.]+)", log):
        if k == start_key:
            start = float(v)
        elif start is not None:
            total += float(v) - start
            start = None
    if start is not None:
        total += duration - start
    return total


class FFmpegProbe(MediaProbe):
    name = "ffmpeg"

    def inspect(self, video_path):
        if not video_path or not os.path.exists(video_path):
            return MediaReport(exists=False)
        info = json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", video_path],
            capture_output=True, text=True).stdout or "{}")
        streams = info.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), None)
        audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
        duration = float(info.get("format", {}).get("duration", 0) or 0)
        report = MediaReport(exists=True, duration_s=duration, has_video=bool(video), has_audio=bool(audio),
                             width=int(video["width"]) if video else 0, height=int(video["height"]) if video else 0,
                             size_mb=os.path.getsize(video_path) / 1e6)
        if audio and duration:
            log = _ff(["-i", video_path, "-vn", "-af",
                       f"volumedetect,silencedetect=noise={self.options.get('silence_db', -45)}dB:d=0.5"])
            mean = re.search(r"mean_volume:\s*(-?[\d.]+|-inf)", log)
            peak = re.search(r"max_volume:\s*(-?[\d.]+|-inf)", log)
            report.audio_mean_db = float(mean.group(1)) if mean and mean.group(1) != "-inf" else -120.0
            report.audio_max_db = float(peak.group(1)) if peak and peak.group(1) != "-inf" else -120.0
            report.silent_ratio = min(_covered(log, "silence_start", "silence_end", duration) / duration, 1.0)
        if video and duration:
            log = _ff(["-i", video_path, "-an", "-vf", "blackdetect=d=0.2:pix_th=0.10"])
            black = sum(float(d) for d in re.findall(r"black_duration:\s*([\d.]+)", log))
            report.black_ratio = min(black / duration, 1.0)
        return report
