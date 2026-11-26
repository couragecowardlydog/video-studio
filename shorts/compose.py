"""Graphics over footage: every frame's graphics are drawn with Pillow and piped into ffmpeg's overlay."""
import os
import subprocess
import sys

from PIL import Image

from .core import FPS, H, W, log
from .graphics.captions import Captions, LayerCaptions
from .graphics.lower_thirds import LowerThirds
from .graphics.cards import BeatGraphics
from .graphics.chart import ChartGraphics
from .providers.market import resolve

GRAIN = "noise=alls=5:allf=t+u"


def build_graphics(story, timeline, data):
    """One graphics object (+ optional captions) per beat; also returns timed SFX events."""
    beats = story["beats"]
    out, events, reveal = [], [], {}
    for i, (b, tl) in enumerate(zip(beats, timeline)):
        t0 = tl["start"] / FPS
        if b["kind"] == "chart":
            name = b["series"]
            prev = beats[i - 1] if i else None
            nxt = beats[i + 1] if i + 1 < len(beats) else None
            g = ChartGraphics(b, tl["frames"], data[name], story["data"][name], reveal.get(name, 0.0),
                              cont_in=bool(prev and prev["kind"] == "chart" and prev["series"] == name),
                              cont_out=bool(nxt and nxt["kind"] == "chart" and nxt["series"] == name),
                              tokens=tl["tokens"], t0=t0)
            reveal[name] = float(resolve(data[name], b.get("until", "last")))
        else:
            g = BeatGraphics(b, tl["frames"], tl["tokens"], t0, b["captions"])
        # Try to use LayerCaptions from story layers if available
        cap = None
        if b.get("captions"):
            # Check if we have layer-based captions
            layers = story.get("layers", {})
            text_layer = layers.get("text", {})
            captions_data = text_layer.get("captions", [])
            beat_idx = b.get("index", i)
            
            # Look for caption matching this beat
            matching_caption = None
            for cap_data in captions_data:
                if cap_data.get("beat_index") == beat_idx:
                    matching_caption = cap_data
                    break
            
            if matching_caption:
                # Use layer-based caption
                cap = LayerCaptions(matching_caption, tl["start"])
            elif tl["tokens"]:
                # Fall back to token-based caption
                cap = Captions(tl["tokens"], tl["start"], tl["frames"])
        out.append((g, cap))
        events += [(t0 + t, role) for t, role in g.events]
    # Add lower thirds to graphics
    # Store lower thirds in graphics for rendering
    lower_thirds_info = []
    layers = story.get("layers", {})
    text_layer = layers.get("text", {})
    lower_thirds_data = text_layer.get("lower_thirds", [])
    
    # Create LowerThirds objects and track their timeline
    for lt_data in lower_thirds_data:
        beat_idx = lt_data.get("beat_index", 0)
        if beat_idx < len(timeline):
            lt = LowerThirds(lt_data, timeline[beat_idx]["start"])
            lower_thirds_info.append((lt, lt_data.get("at_second", 0)))

    # Store lower thirds info for rendering
    # We'll attach it to graphics for access in render function
    for i, (g, cap) in enumerate(out):
        g._lower_thirds = []
        for lt, offset in lower_thirds_info:
            # Map lower thirds to graphics frames
            g._lower_thirds.append(lt)

    host = story.get("host") or {}
    if host and timeline and out:
        host_card = LowerThirds({
            "text": f"{host['name']} | {host['channel']}",
            "subtext": host["role"],
            "at_second": 0.8,
            "duration": 3.8,
            "animation": "slide_in_left_300ms",
            "exit_animation": "slide_out_left_300ms",
        }, timeline[0]["start"])
        out[0][0]._lower_thirds.append(host_card)
    
    return out, events, lower_thirds_info


def black_alpha(f, timeline, total, loop):
    """Dip-to-black into title cards; fade out at the very end unless the Short loops."""
    a = 0.0
    for tl in timeline:
        if tl["kind"] == "title" and tl["start"] > 0 and abs(f - tl["start"]) < 8:
            a = max(a, 1 - abs(f - tl["start"]) / 8)
    if not loop and f > total - 18:
        a = max(a, (f - (total - 18)) / 18)
    return round(a, 2)


def render(video, story, timeline, total, out, build, graphics):
    err = open(os.path.join(build, "ffmpeg_final.log"), "w")
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-hide_banner", "-v", "error", "-i", video,
         "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-filter_complex", f"[0:v][1:v]overlay=0:0:format=auto,{GRAIN},format=yuv420p[v]", "-map", "[v]",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS),
         "-movflags", "+faststart", "-an", out],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err)
    blank = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    loop = bool(story.get("loop"))
    last_state, last_bytes, bi = None, None, 0
    try:
        for f in range(total):
            while bi + 1 < len(timeline) and f >= timeline[bi + 1]["start"]:
                bi += 1
            (g, cap), lf = graphics[bi], f - timeline[bi]["start"]
            cst = cap.state(lf / FPS) if cap else None
            third_states = tuple(lt.state(lf / FPS) for lt in getattr(g, "_lower_thirds", []))
            state = (bi, g.frame_state(lf), cst, third_states, black_alpha(f, timeline, total, loop))
            if state != last_state:
                canvas = blank.copy()
                g.draw(canvas, lf)
                if cap:
                    cap.draw(canvas, cst)
                for lt, lt_state in zip(getattr(g, "_lower_thirds", []), third_states):
                    lt.draw(canvas, lt_state)
                if state[-1] > 0:
                    canvas.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * state[-1]))))
                last_state, last_bytes = state, canvas.tobytes()
            proc.stdin.write(last_bytes)
            if f % (FPS * 5) == 0:
                log(f"    {f / FPS:5.1f}s / {total / FPS:.1f}s")
        proc.stdin.close()
    except BrokenPipeError:
        pass
    if proc.wait():
        err.close()
        sys.exit("Final encode failed:\n" + open(err.name).read()[-3000:])
    err.close()
