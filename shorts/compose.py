"""Graphics over footage: every frame's graphics are drawn with Pillow and piped into ffmpeg's overlay."""
import os
import subprocess
import sys

from PIL import Image

from .core import FPS, H, W, log
from .design import CAPTION_POSITIONS, HEADER_Y, SECTION_STYLES
from .graphics.captions import Captions, LayerCaptions
from .graphics.lower_thirds import LowerThirds
from .graphics.cards import BeatGraphics
from .graphics.text import KICKER_H
from .graphics.chart import ChartGraphics
from .graphics import generated, news
from .providers.market import resolve

GRAIN = "noise=alls=5:allf=t+u"


def build_graphics(story, timeline, data):
    """One graphics object (+ optional captions) per beat; also returns timed SFX events."""
    beats = story["beats"]
    out, events, reveal = [], [], {}
    for i, (b, tl) in enumerate(zip(beats, timeline)):
        if i == len(beats) - 1 and (story.get("host") or {}).get("channel"):
            b = {**b, "brand": story["host"]["channel"]}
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
        elif b["kind"] == "graphic":
            g = generated.build(b, tl["frames"], tl["tokens"], t0)
        else:
            g = BeatGraphics(b, tl["frames"], tl["tokens"], t0, b["captions"])
        cap = None
        if b.get("captions"):
            if tl["tokens"]:
                cap = Captions(tl["tokens"], tl["start"], tl["frames"])
            else:
                # No word timings: fall back to the planned layer caption for this beat.
                text_layer = story.get("layers", {}).get("text", {})
                beat_idx = b.get("index", i)
                planned = next((c for c in text_layer.get("captions", []) if c.get("beat_index") == beat_idx), None)
                if planned:
                    cap = LayerCaptions(planned, tl["start"])
            if cap:
                cap.y = CAPTION_POSITIONS[SECTION_STYLES[b["section"]]["caption_position"]]
        out.append((g, cap))
        events += [(t0 + t, role) for t, role in g.events]

    # Each graphic names its own source, so the only strip is the presenter's, on the first beat.
    for g, _ in out:
        g._lower_thirds = []
    host = story.get("host") or {}
    host_cards = []
    chrome = news.chrome(story, [tl["frames"] for tl in timeline], FPS)
    for (g, _), c in zip(out, chrome):
        g._lower_thirds.append(c)
    if host and timeline and out and not chrome:     # an edition's rail already says whose bulletin it is
        y = HEADER_Y if beats[0]["kind"] in ("hook", "title", "end") else HEADER_Y + KICKER_H + 16 + 42 + 20
        host_card = LowerThirds({
            "text": host["name"],
            "subtext": f"{host['role']} · {host['channel']}",
            "at_second": 0.8,
            "duration": 3.8,
            "animation": "slide_in_left_300ms",
            "exit_animation": "slide_out_left_300ms",
        }, timeline[0]["start"], y=y)
        out[0][0]._lower_thirds.append(host_card)
        host_cards.append(host_card)

    return out, events, host_cards


def black_alpha(f, timeline, total, loop, beats=None):
    """Dip-to-black into title cards; fade out at the very end unless the Short loops."""
    a = 0.0
    for tl in timeline:
        if tl["kind"] == "title" and tl["start"] > 0 and abs(f - tl["start"]) < 8:
            a = max(a, 1 - abs(f - tl["start"]) / 8)
    if beats:
        for i, tl in enumerate(timeline[1:], 1):
            beat_index = tl.get("index", i)
            if beat_index <= 0 or beat_index >= len(beats):
                continue
            previous = beats[beat_index - 1].get("section")
            current = beats[beat_index].get("section")
            transition = SECTION_STYLES.get(current, {}).get("transition")
            if previous != current and transition in ("pattern_interrupt", "emphasis_cut"):
                a = max(a, 1 - abs(f - tl["start"]) / 5)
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
            state = (bi, g.frame_state(lf), cst, third_states,
                     black_alpha(f, timeline, total, loop, story.get("beats")))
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
