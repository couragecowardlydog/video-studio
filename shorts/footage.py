"""Footage: pick the best clip window per shot, then render graded, exposure-matched, moving shots."""
import json
import math
import os
import sys
import time

from . import footage_judge
from .core import BG, FPS, GRADE, H, ROOT, W, key, log, probe_duration, run
from .providers import pexels

LOW_FIT = 4           # judged 0-3: off-topic, a last resort
DOWNLOADS_PER_SHOT = 3
DARK_LUMA = 40        # mean YAVG below this renders as a near-black screen
TARGET_LUMA = 100     # signalstats YAVG most shots are matched towards
MOTION = 0.06         # slow push-in/pull-out amount per shot
PUNCH = 0.12          # extra zoom on an emphasis word

# Layer-based motion constants
LAYER_MOTION_PUSH_IN_2S = 0.10        # 20% zoom over 2s for push_in_2s
LAYER_MOTION_ZOOM_IN_1S = 0.25        # 50% zoom over 1s for zoom_in_1s
LAYER_MOTION_CUT_DURATION = 0.3       # 300ms per clip for cuts_0.3s_per_clip


def analyze(clip, cache_dir):
    cache = os.path.join(cache_dir, os.path.basename(clip) + ".json")
    if os.path.exists(cache):
        return json.load(open(cache))
    out = run(["ffmpeg", "-v", "error", "-i", clip, "-an", "-vf",
               "fps=6,scale=160:-2,signalstats,select='gte(scene,0)',metadata=print:file=-", "-f", "null", "-"])
    samples, cur = [], None
    for line in out.splitlines():
        if line.startswith("frame:"):
            cur = {"t": float(line.split("pts_time:")[1])}
            samples.append(cur)
        elif cur is not None and "=" in line:
            k, v = line.strip().split("=", 1)
            if k == "lavfi.scene_score":
                cur["motion"] = float(v)
            elif k == "lavfi.signalstats.YAVG":
                cur["luma"] = float(v)
    data = {"duration": probe_duration(clip), "samples": samples}
    json.dump(data, open(cache, "w"))
    return data


def best_window(a, dur, used, min_start=0.0):
    """(score, in_point, speed, mean_luma) for the best stretch of a clip, or None."""
    length = a["duration"]
    if length < dur:
        if min_start:
            return None
        lum = [x.get("luma", 120) for x in a["samples"]] or [120]
        return (-5.0, 0.0, max(length / dur, 0.5), sum(lum) / len(lum))
    best = None
    s = max(min_start, 0.4 if length > dur + 0.8 else 0.0)
    while s + dur <= length - 0.05:
        win = [x for x in a["samples"] if s <= x["t"] < s + dur]
        if win and not any(s < e and s + dur > b for b, e in used):
            motion = sum(x.get("motion", 0) for x in win) / len(win)
            luma = sum(x.get("luma", 120) for x in win) / len(win)
            score = min(motion, 0.04) * 25
            score -= 4 if max((x.get("motion", 0) for x in win[1:]), default=0) > 0.3 else 0   # internal cut
            # Near-black stretches stay black even after the gamma lift and fail the black-frames gate:
            # a last resort, whatever their relevance.
            score -= 8.0 if luma < DARK_LUMA else (1.5 if luma < 55 else 0)
            if best is None or score > best[0]:
                best = (score, s, 1.0, luma)
        s += 0.25
    return best


def _clip_id(item):
    return item["url"].rstrip("/").rsplit("-", 1)[-1]


def relevance(item, rank):
    """Vision fit (0-10) when the judge saw the clip, else literal title overlap; plus a small rank prior."""
    if item.get("fit") is not None:
        return 0.7 * (item["fit"] - 5) - (3.0 if item["fit"] < LOW_FIT else 0) - 0.1 * rank
    overlap = pexels.match(item["query"], item["url"])
    return 2.0 * overlap - (1.5 if overlap == 0 else 0) - 0.3 * rank


def _pools(story, jobs, api_key, cache_root, analysis_dir, banned):
    """Per shot: search every query, judge the candidates from their preview frames, download the best few."""
    topic = story.get("title", "")
    beats = story.get("beats", [])
    for job in jobs:
        tl, shot = job["tl"], job["shot"]
        seen, cands = set(), []
        for q in shot["queries"]:
            for c in pexels.search(q, api_key, cache_root, log=log):
                if c["id"] not in seen and str(c["id"]) not in banned:
                    seen.add(c["id"])
                    cands.append(c)
        line = beats[tl["index"]].get("vo", "") if tl["index"] < len(beats) else ""
        job.update(cands=cands, topic=topic, line=line, query=" / ".join(shot["queries"]))
    t = time.time()
    verdicts = footage_judge.rate(jobs, cache_root, os.path.join(analysis_dir, "judge"))
    judged = sum(v is not None for v in verdicts)
    if jobs:
        log(f"    footage judge: {judged}/{len(jobs)} shots scored from preview frames ({time.time() - t:.1f}s)")
    for job, scores in zip(jobs, verdicts):
        if scores:
            order = sorted(job["cands"], key=lambda c: (-scores.get(c["id"], {"fit": -1})["fit"], c["rank"]))
        else:
            order = pexels.title_order(job["cands"])
        items = []
        for c in order:
            if len(items) >= DOWNLOADS_PER_SHOT:
                break
            item = pexels.download(c, cache_root, log=log)
            if item:
                v = (scores or {}).get(c["id"], {})
                items.append({**item, "fit": v.get("fit"), "why": v.get("why")})
        job["pool"] = items
        job["judged"] = "vision" if scores else "title"
        best = items[0] if items else None
        log(f"    '{job['query']}': {len(job['cands'])} candidates -> "
            + (f"{pexels.title(best)} ({'fit ' + str(best['fit']) if best['fit'] is not None else 'title match'})"
               if best else "none"))


def select(story, timeline, api_key, analysis_dir):
    cache_root = os.path.join(ROOT, "media", "pexels")
    banned = {str(x) for x in story.get("exclude", [])}
    usage, by_beat = {}, {}
    loop_shot = timeline[-1]["shots"][-1] if story.get("loop") and timeline[-1]["kind"] == "end" else None
    hook_shot = timeline[0]["shots"][0] if loop_shot else None
    if hook_shot is not None and hook_shot["queries"] is None:
        # The opening frame is a graphic or the host, so there is no clip to loop back into.
        loop_shot = hook_shot = None
    jobs = [{"tl": tl, "shot": shot} for tl in timeline for shot in tl["shots"]
            if shot["queries"] is not None and shot is not loop_shot]
    _pools(story, jobs, api_key, cache_root, analysis_dir, banned)
    pools = {id(j["shot"]): j for j in jobs}

    for tl in timeline:
        prev = by_beat.get(tl["index"] - 1, set())
        for shot in tl["shots"]:
            if shot["queries"] is None:
                shot.update({"clip": None, "credit": None})
                continue
            if shot is loop_shot:
                continue
            job = pools[id(shot)]
            pool = [(item, rank) for rank, item in enumerate(job["pool"]) if _clip_id(item) not in banned]
            if not pool:
                sys.exit(f"No footage for beat {tl['index'] + 1}: {shot['queries']}")
            dur = shot["frames"] / FPS
            min_start = loop_shot["frames"] / FPS + 0.2 if shot is hook_shot else 0.0
            best = None
            for item, rank in pool:
                used = usage.get(item["url"], [])
                w = best_window(analyze(item["path"], analysis_dir), dur, used, min_start)
                if not w:
                    continue
                score = w[0] + relevance(item, rank) - 6.0 * len(used) - (3 if item["url"] in prev else 0)
                if shot is not tl["shots"][0] and item["query"] == tl["shots"][0].get("query"):
                    score -= 0.5
                if best is None or score > best[0]:
                    best = (score, item, w)
            if best is None:
                sys.exit(f"Footage pool exhausted for beat {tl['index'] + 1}; add more queries.")
            _, item, (_, s, speed, luma) = best
            usage.setdefault(item["url"], []).append((s, s + dur * speed))
            by_beat.setdefault(tl["index"], set()).add(item["url"])
            shot.update({"clip": item["path"], "in": round(s, 3), "speed": round(speed, 3), "luma": round(luma, 1),
                         "query": item["query"], "credit": {"author": item["author"], "url": item["url"]},
                         "fit": item.get("fit"), "why": item.get("why"), "judged": job["judged"]})

    if loop_shot:
        # The end shot is the stretch of the hook clip just before the hook's in-point,
        # so the last frame flows straight into the first one when the Short loops.
        d = loop_shot["frames"] / FPS
        loop_shot.update({k: hook_shot.get(k) for k in ("clip", "speed", "query", "credit", "luma", "fit", "why", "judged")})
        loop_shot["in"] = round(hook_shot["in"] - d, 3)
        loop_shot["motion"] = "loop"
        hook_shot["motion"] = "loop"


def _gamma(luma):
    if not luma or luma < 5:
        return 0.97
    g = math.log(luma / 255) / math.log(TARGET_LUMA / 255)
    return 0.97 * min(1.3, max(0.85, 1 + 0.5 * (g - 1)))


def _merge_eq_param(vf, param_name, param_value):
    """Merge an eq parameter into existing eq filter in filter chain.
    
    Args:
        vf: filter chain string
        param_name: "brightness", "contrast", "saturation", etc.
        param_value: value for the parameter
    
    Returns:
        updated filter chain with merged parameter
    """
    filters = vf.split(",")
    new_filters = []
    found_eq = False
    
    for f in filters:
        if f.startswith("eq="):
            # Found eq filter - merge new param
            if f"{param_name}=" in f:
                # Replace existing param
                parts = f[3:].split(":")  # Remove "eq=" and split by colons
                new_parts = []
                for part in parts:
                    if not part.startswith(param_name + "="):
                        new_parts.append(part)
                new_parts.append(f"{param_name}={param_value}")
                f = "eq=" + ":".join(new_parts)
            else:
                # Add new param
                f = f + ":" + param_name + "=" + param_value
            found_eq = True
        new_filters.append(f)
    
    return ",".join(new_filters)


def _apply_color_grade(vf, color_grade, default_contrast=1.07, default_saturation=0.86):
    """Merge color grading into existing eq filter in FFmpeg chain.
    
    Instead of appending duplicate filters, this merges color parameters
    into existing eq/saturation filters to avoid FFmpeg errors.
    
    Args:
        vf: existing filter chain string (may contain eq= or saturation=)
        color_grade: dict with saturation, brightness, contrast, temp_k
        default_contrast: default contrast from GRADE (1.07)
        default_saturation: default saturation from GRADE (0.86)
    
    Returns:
        updated filter chain with merged color correction
    """
    if not color_grade:
        return vf
    
    # Extract layer color values (layer values override defaults)
    saturation = color_grade.get("saturation", 0)
    contrast = color_grade.get("contrast", 1.0)
    brightness = color_grade.get("brightness", 0)
    
    # Apply layer adjustments: layer values are relative to current state
    # E.g., saturation=0.86 baseline, layer_saturation=10 means 0.86 * (1 + 0.1) = 0.946
    merged_saturation = default_saturation * (1.0 + saturation / 100.0) if saturation else default_saturation
    merged_contrast = default_contrast * contrast
    
    # Brightness is absolute adjustment
    brightness_norm = brightness / 100.0 if brightness else 0.0
    
    # Build merged eq filter with all parameters
    eq_params = [
        f"contrast={merged_contrast:.2f}",
        f"saturation={merged_saturation:.2f}"
    ]
    if brightness_norm != 0.0:
        eq_params.append(f"brightness={brightness_norm:.3f}")
    
    merged_eq = "eq=" + ":".join(eq_params)
    
    # Remove old eq/saturation filters from chain and insert merged one
    # Split by comma to find filter names
    filters = vf.split(",")
    new_filters = []
    for f in filters:
        # Skip old eq= or saturation= filters (but keep gamma if it's there)
        if f.startswith("eq=") or f.startswith("saturation="):
            # We'll insert merged_eq later
            continue
        new_filters.append(f)
    
    # Rejoin and add merged eq filter
    result = ",".join(new_filters)
    if result and not result.endswith(","):
        result += ","
    result += merged_eq
    
    return result


def _get_motion_strategy(shot, motion_type):
    """Determine motion zoom expression based on layer motion metadata.
    
    Args:
        shot: shot dict with 'motion' field or legacy properties
        motion_type: "push_in_2s", "zoom_in_1s", "cuts_0.3s_per_clip", "static", etc.
    
    Returns:
        (zoom_expr, punch_override) tuple for use in _zoom_expr
    """
    # Motion strategy overrides for layer-based motion
    # These are applied during video rendering in _zoom_expr
    
    if motion_type == "push_in_2s":
        # 20% zoom over 2 seconds - stored as "push_in" in motion field
        shot["_layer_motion"] = {"type": "push_in", "amount": LAYER_MOTION_PUSH_IN_2S}
    elif motion_type == "zoom_in_1s":
        # 50% zoom over 1 second
        shot["_layer_motion"] = {"type": "zoom_in", "amount": LAYER_MOTION_ZOOM_IN_1S}
    elif motion_type == "static":
        # No motion
        shot["_layer_motion"] = {"type": "static", "amount": 0}
    elif motion_type == "cuts_0.3s_per_clip":
        # Montage cuts - handled via clip selection, not zoom
        shot["_layer_motion"] = {"type": "cuts", "duration_ms": 300}
    else:
        # Default fallback
        shot["_layer_motion"] = None
    
    return shot


def _zoom_expr(n, mode, punch, shot=None):
    if mode == "loop":
        z = "1.03"                      # static framing so the loop seam is invisible
    elif mode == "push_in":
        # Layer-based push_in: 20% zoom over n frames (2 seconds)
        z = f"(1+{LAYER_MOTION_PUSH_IN_2S}*on/{n})"
    elif mode == "zoom_in":
        # Layer-based zoom_in: 50% zoom over n frames (1 second)
        z = f"(1+{LAYER_MOTION_ZOOM_IN_1S}*on/{n})"
    elif mode == "static":
        # Layer-based static: no zoom
        z = "1.0"
    elif mode == "cuts":
        # Layer-based cuts: handled via clip selection, not zoom motion
        z = "1.0"
    elif mode == "out":
        z = f"({1 + MOTION}-{MOTION}*on/{n})"
    else:
        z = f"(1+{MOTION}*on/{n})"
    if punch is not None:
        z += f"+{PUNCH}*min(1,max(0,(on-{punch}+1)/2))"
    return z


def _apply_emphasis_effect(vf, emphasis_effect, n):
    """Apply emphasis effect to filter chain (zoom, hold, slow_push_in, pan).
    
    Args:
        vf: existing filter chain
        emphasis_effect: dict with type, intensity, duration_s, timing
        n: total frames for the shot
    
    Returns:
        updated filter chain
    """
    if not emphasis_effect or "type" not in emphasis_effect:
        return vf
    
    effect_type = emphasis_effect["type"]
    intensity = emphasis_effect.get("intensity", 0.5)  # 0.0-1.0
    duration_s = emphasis_effect.get("duration_s", 1.0)
    
    if effect_type == "zoom_in":
        # Zoom from 100% to (100% + 50%*intensity)% over duration
        zoom_amount = 1.0 + (0.5 * intensity)
        # Use zoompan to zoom in over the specified duration
        # This is complex in FFmpeg; we'll use a scale+crop approach
        # For now, return vf unchanged (better handling needs more complex logic)
        pass
    
    elif effect_type == "hold":
        # Freeze frame - no motion, just static hold
        # This prevents the normal zoom motion
        # We handle this by using zoom=1.0 (no zoom)
        pass
    
    elif effect_type == "slow_push_in":
        # Gradual zoom in over duration
        # Same as push_in but controlled via intensity
        # intensity 0.5 = 20% zoom, intensity 1.0 = 40% zoom
        zoom_amount = 1.0 + (0.4 * intensity)
        pass
    
    elif effect_type == "pan":
        # Pan left or right - more advanced
        # Would need to adjust the x offset in zoompan
        pass
    
    # For now, emphasis effects are applied via motion strategy
    # More advanced implementations can enhance the filter chain directly
    return vf



def render(timeline, story, build):
    paths, k = [], 0
    layers = story.get("layers", {})
    visual_compositions = layers.get("visual", {}).get("compositions", [])
    pacing_shot_durations = layers.get("pacing", {}).get("shot_durations", [])
    emphasis_moments = layers.get("pacing", {}).get("emphasis_moments", [])
    
    # Build a lookup for emphasis effects by beat index
    emphasis_by_beat = {em["beat_index"]: em for em in emphasis_moments}
    
    for tl in timeline:
        for shot_idx, shot in enumerate(tl["shots"]):
            n = shot["frames"]
            beat_index = tl["index"] if "index" in tl else None
            
            # Get layer metadata for this beat
            composition = None
            shot_duration = None
            if beat_index is not None and beat_index < len(visual_compositions):
                composition = visual_compositions[beat_index]
            if beat_index is not None and beat_index < len(pacing_shot_durations):
                shot_duration = pacing_shot_durations[beat_index]
            
            if shot["clip"] is None:
                vf = "vignette=angle=PI/4"
                src = ["-f", "lavfi", "-i", f"color=c=0x{BG[0]:02x}{BG[1]:02x}{BG[2]:02x}:s={W}x{H}:r={FPS}"]
            else:
                # Apply layer-based motion if available
                if composition and "motion" in composition:
                    motion = composition["motion"]
                    _get_motion_strategy(shot, motion)
                    mode = (shot.get("_layer_motion") or {}).get("type") or shot.get("motion") or ("in" if k % 2 == 0 else "out")
                else:
                    mode = shot.get("motion") or ("in" if k % 2 == 0 else "out")
                
                k += 1
                vf = (f"setpts=PTS/{shot['speed']},fps={FPS},"
                      f"scale={2 * W}:{2 * H}:force_original_aspect_ratio=increase:flags=lanczos,"
                      f"crop={2 * W}:{2 * H},setsar=1,tpad=stop_mode=clone:stop_duration=3,"
                      f"zoompan=z='{_zoom_expr(n, mode, shot['punch'])}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2'"
                      f":d=1:s={W}x{H}:fps={FPS},{GRADE.format(gamma=_gamma(shot.get('luma')))}")
                
                # Apply color grading from visual layer
                if composition and "color_grade" in composition:
                    vf = _apply_color_grade(vf, composition["color_grade"])
                
                # Apply emphasis effects from pacing layer
                if beat_index in emphasis_by_beat:
                    emphasis_effect = emphasis_by_beat[beat_index]
                    # Store emphasis effect for motion strategy
                    if "type" in emphasis_effect:
                        shot["_emphasis_effect"] = emphasis_effect
                
                if tl["kind"] == "headline":
                    # Merge eq filters to avoid FFmpeg conflicts
                    vf += ",gblur=sigma=14"
                    # Merge brightness adjustment into existing eq filter
                    vf = _merge_eq_param(vf, "brightness", "-0.06")
                src = ["-ss", str(shot["in"]), "-i", shot["clip"]]
            out = os.path.join(build, f"shot_{key(src, vf, n)}.mp4")
            if not os.path.exists(out):
                run(["ffmpeg", "-y", "-v", "error", *src, "-vf", vf, "-frames:v", str(n), "-an",
                     "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
                     "-video_track_timescale", "15360", out])
            paths.append(out)
    concat = os.path.join(build, "concat.txt")
    with open(concat, "w") as f:
        f.writelines(f"file '{p}'\n" for p in paths)
    video = os.path.join(build, "video.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", concat, "-c", "copy", video])
    return video
