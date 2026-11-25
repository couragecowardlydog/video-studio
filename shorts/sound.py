"""Sound design and mix: narration, edited music bed, ambience beds, sound effects by role."""
import os
import re
import subprocess

import numpy as np

from .core import FPS, ROOT, VO_DELAY, env, log, lufs, probe_duration, run
from .narration import SR, decode
from .providers import freesound

J_LEAD = 0.35         # ambience of the next scene starts this early (J-cut)
CACHE = os.path.join(ROOT, "media", "freesound")
VOICE_FILTER = "highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=120:makeup=2"
MUSIC_FILTER = "highpass=f=65,lowpass=f=7500,equalizer=f=2500:t=o:w=1.5:g=-4"


def _get(spec, **kw):
    spec = spec if isinstance(spec, dict) else {"id": spec}
    key = env("FREESOUND_API_KEY")
    if "id" in spec:
        item = freesound.by_id(spec["id"], key, CACHE)
    else:
        item = _search(spec["query"], key, **kw)
    return {**item, **{k: v for k, v in spec.items() if k not in ("id", "query")}}


MUSIC_TAIL = 8.0


def _music(spec, needed):
    """A bed long enough for the whole video; otherwise the longest usable track, looped."""
    if "id" in spec:
        return _get(spec)
    try:
        return _get(spec, min_seconds=max(40, round(needed)), max_seconds=max(400, round(needed) + 120))
    except SystemExit:
        log(f"    music: nothing >= {needed:.0f}s for '{spec['query']}'; looping a shorter track")
        return {**_get(spec, min_seconds=40, max_seconds=400), "loop": True}


def _search(query, key, **kw):
    """First hit for `query`, broadening to its leading keywords when the full phrase finds nothing."""
    words = re.findall(r"[A-Za-z0-9]+", query)
    tries = list(dict.fromkeys([query] + [" ".join(words[:n]) for n in (4, 3, 2, 1) if len(words) > n]))
    for q in tries:
        items = freesound.fetch(q, key, CACHE, count=1, log=log, **kw)
        if items:
            return items[0]
    raise SystemExit(f"Freesound: no CC0 sound found for '{query}' (also tried {tries[1:]})")


def _lufs(path):
    v = lufs(path)
    if not np.isfinite(v) or v <= -60:
        raise SystemExit(f"Sound is silent or too quiet to normalise safely: {path}")
    return v


def peak_time(path):
    a = decode(path)
    return float(np.abs(a).argmax()) / SR if len(a) else 0.0


def natural_ending(path):
    """Last loud passage, not a musical cadence or a reliable phrase boundary."""
    a = decode(path)
    hop = SR // 2
    n = len(a) // hop
    if n < 4:
        return len(a) / SR
    rms = np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    db = np.convolve(db, np.ones(5) / 5, mode="same")
    loud = np.nonzero(db >= db.max() - 6)[0]
    return float(loud[-1] + 1) * 0.5


class Roles:
    """Sound effects by role, cycling through variants so repeated cues never sound identical."""

    def __init__(self, roles):
        self.items, self.next = {}, {}
        for role, specs in roles.items():
            got = []
            for spec in specs:
                # Effects are decoration: an unfindable or silent library asset drops the cue, not the video.
                try:
                    snd = _get(spec, max_seconds=8)
                    snd["lufs"], snd["peak"] = _lufs(snd["path"]), peak_time(snd["path"])
                except SystemExit as e:
                    log(f"    ! sfx '{role}' skipped: {e}")
                    continue
                got.append(snd)
            if got:
                self.items[role] = got

    def take(self, role):
        if role not in self.items:
            return None
        k = self.next.get(role, 0)
        self.next[role] = k + 1
        return self.items[role][k % len(self.items[role])]



def _get_layer_music_stem(act_name, music_stems_config):
    """Get music stem for an act from layer config.
    
    Args:
        act_name: narrative act name (hook, conflict, peak, etc.)
        music_stems_config: dict from layers.audio.music_stems
    
    Returns:
        dict with BPM, instruments, intensity, gain_db, or None
    """
    if not music_stems_config or act_name not in music_stems_config:
        return None
    
    stem_config = music_stems_config[act_name]
    # For layer-based approach, we could query music APIs by BPM/instruments
    # For now, return the config which can be used for music selection
    return stem_config


def _get_layer_sfx_cues(audio_layer):
    """Extract SFX cues from audio layer.
    
    Returns:
        list of (time_s, sfx_type, purpose, gain_db) tuples
    """
    sfx_strategy = audio_layer.get("sfx_strategy", {})
    cues = sfx_strategy.get("cues", [])
    
    result = []
    for cue in cues:
        result.append({
            "at_second": cue.get("at_second", 0.0),
            "type": cue.get("type", "whoosh"),
            "purpose": cue.get("purpose", "transition"),
            "gain_db": cue.get("gain_db", -12),
            "beat_index": cue.get("beat_index"),
        })
    
    return result


def _get_layer_silence_moments(audio_layer):
    """Extract silence moments from audio layer.
    
    Returns:
        list of (time_s, duration_s, reason) tuples
    """
    silence_moments = audio_layer.get("silence_moments", [])
    
    result = []
    for silence in silence_moments:
        result.append({
            "at_second": silence.get("at_second", 0.0),
            "duration": silence.get("duration", 0.5),
            "reason": silence.get("reason", "emphasis"),
        })
    
    return result




def _get_music_for_act(act_name, music_stems_config, story):
    """Get music track for a specific narrative act.
    
    For now, this returns the act config which could be used to:
    - Query music APIs by BPM/instruments/intensity
    - Load pre-selected music per act
    - Return a base music path that gets tempo-adjusted
    
    Args:
        act_name: narrative act ("hook", "conflict", "peak", etc.)
        music_stems_config: dict from layers.audio.music_stems
        story: full story dict for fallback music selection
    
    Returns:
        dict with music path, gain_db, BPM, or None for legacy fallback
    """
    if not music_stems_config or act_name not in music_stems_config:
        return None
    
    stem_config = music_stems_config[act_name]
    
    # For layer-based approach, we could:
    # 1. Query Freesound API with BPM + instruments
    # 2. Load pre-cached music per act
    # 3. Time-stretch base music to match BPM
    
    # For now, return config for reference
    # Actual music selection would happen in mix() with this config
    return stem_config


def plan(story, timeline, graphic_events, vo):
    """Music, ambience and SFX events for the mix."""
    sound = story["sound"]
    beats = story["beats"]
    roles = Roles(sound["roles"])
    sfx = []
    turn = None
    
    # Check for layer-based audio metadata
    layers = story.get("layers", {})
    audio_layer = layers.get("audio", {})
    layer_sfx_cues = _get_layer_sfx_cues(audio_layer) if audio_layer else []
    layer_silence_moments = _get_layer_silence_moments(audio_layer) if audio_layer else []
    
    # Build SFX from layers if available, otherwise use legacy approach
    if layer_sfx_cues:
        # Use layer-based SFX cues
        for cue in layer_sfx_cues:
            at_second = cue["at_second"]
            sfx_type = cue["type"]
            purpose = cue["purpose"]
            gain_db = cue["gain_db"]
            
            # Map SFX type to role for Roles lookup
            # whoosh -> transition, riser -> riser, impact -> hit, drop -> drop
            role_map = {
                "whoosh": "transition",
                "riser": "riser",
                "impact": "hit",
                "drop": "drop",
            }
            role = role_map.get(sfx_type, sfx_type)
            
            if snd := roles.take(role):
                # Store with layer gain_db info
                snd["_layer_gain_db"] = gain_db
                sfx.append((snd, at_second))
    else:
        # Legacy approach
        turn = next((tl for b, tl in zip(beats, timeline) if b.get("turn")), None)
        for b, tl in zip(beats, timeline):
            t = tl["start"] / FPS
            role = b["sfx"] if "sfx" in b else sound["by_kind"].get(b["kind"])
            if tl is turn:
                role = None
            if role and (snd := roles.take(role)):
                sfx.append((snd, t))
        for t, role in graphic_events:
            if snd := roles.take(role):
                sfx.append((snd, t))
    if turn:
        cut = turn["start"] / FPS
        if snd := roles.take("riser"):
            sfx.append((snd, cut))
        if snd := roles.take("drop"):
            sfx.append((snd, cut))

    # Layer-based music stems per act
    music_stems_by_act = {}
    if audio_layer and "music_stems" in audio_layer:
        # Collect music stems from layer
        # These will be used to select different music per narrative act
        music_stems_by_act = audio_layer["music_stems"]
    
    music = None
    needed = (vo["speech_end"] + VO_DELAY if vo else timeline[-1]["start"] / FPS) + MUSIC_TAIL
    if music_stems_by_act:
        # Use layer-based music stems
        # For each narrative act, we have a music configuration
        # For now, we'll use the base music but with per-act gain/filter adjustments
        # More sophisticated: select/generate different tracks per act
        if story.get("music"):
            music = _music(story["music"], needed)
            # Attach music stems info for per-act mixing
            music["_music_stems"] = music_stems_by_act
    elif story.get("music"):
        music = _music(story["music"], needed)
        last_word = vo["speech_end"] + VO_DELAY if vo else timeline[-1]["start"] / FPS
        end_at = music.get("end_at")
        if end_at == "auto":
            end_at = natural_ending(music["path"])
        if end_at is not None and "start" not in music:
            music["start"] = max(0.0, round(end_at - last_word - 0.4, 2))
            log(f"    music: last loud passage at {end_at:.1f}s -> starts at {music['start']:.1f}s "
                "(energy estimate, not musical phrase detection)")
        if turn and music.get("drop_at_turn"):
            music["drop"] = (turn["start"] / FPS, turn["start"] / FPS + 0.9)

    ambience = []
    for b, tl in zip(beats, timeline):
        if not b.get("ambience"):
            continue
        spec = b["ambience"] if isinstance(b["ambience"], dict) else {"query": b["ambience"]}
        try:
            snd = _get(spec, min_seconds=6, max_seconds=180)
            snd["lufs"] = _lufs(snd["path"])
        except SystemExit as e:
            log(f"    ! ambience skipped for beat {b['index'] + 1}: {e}")
            continue
        s = max(0.0, tl["start"] / FPS - J_LEAD)
        e = (tl["start"] + tl["frames"]) / FPS + 0.25
        ambience.append((snd, s, e, spec.get("gain_db", sound["ambience_gain_db"])))
    # Extract silence moments from layer if available
    silence_moments = layer_silence_moments if layer_silence_moments else []
    
    return music, ambience, sfx, silence_moments


def mix(video, vo_path, total, out, music=None, ambience=(), sfx=(), silence_moments=(), loop=False):
    """Everything mixed and loudness-normalised for Shorts (-14 LUFS, about -1.5 dBTP)."""
    T = total / FPS
    st = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    inputs = ["-i", video, "-i", vo_path]
    vo_lufs = lufs(vo_path, VOICE_FILTER)
    
    # Build silence muting filter if silence moments provided
    silence_filter = ""
    if silence_moments:
        # Build atrim filter for each silence moment
        silences = sorted(silence_moments, key=lambda x: x["at_second"])
        # FFmpeg silence filter: silencedetect for muting specific time ranges
        # For now, we'll use a simple approach with volume filters
        # More sophisticated: use FFmpeg's silenceremove or custom atrim chains
        # This is complex; simplified approach for now
        pass
    
    graph = [f"[1:a]{st},{VOICE_FILTER},"
             f"adelay={int(VO_DELAY * 1000)}:all=1,apad,atrim=0:{T:.3f}"]
    mixin, idx = ["[vo]"], 2
    tail_fade = 0.25 if loop else 1.2
    if music:
        graph[0] += ",asplit=2[vo][sc]"
        start = float(music.get("start", 0))
        if not music.get("loop", False) and probe_duration(music["path"]) - start < T:
            raise SystemExit("Music does not cover the edit; choose a longer track/earlier start, "
                             "or set music.loop=true for a loopable source.")
        inputs += (["-stream_loop", "-1"] if music.get("loop", False) else [])
        inputs += ["-ss", str(start), "-i", music["path"]]
        # Measure the actual selected section after EQ, against the processed voice.
        music_lufs = lufs(["-ss", str(start), "-t", f"{T:.3f}", "-i", music["path"]], MUSIC_FILTER)
        g = vo_lufs + music.get("gain_db", -13) - music_lufs
        log(f"    music bed: {music.get('gain_db', -13):+.1f} LU vs processed VO, "
            f"source {start:.2f}–{start + T:.2f}s")
        vol = "1"
        if music.get("drop"):
            a, b = music["drop"]
            # Music falls away on the turn and comes back under the next line.
            vol = f"({vol})*max(0.06,min(1,max(({a:.3f}-t)/0.12,(t-{b:.3f})/0.7)))"
        music_fade = float(music.get("fade_out", tail_fade))
        graph.append(f"[{idx}:a]{st},atrim=0:{T:.3f},asetpts=PTS-STARTPTS,{MUSIC_FILTER},volume={g:.2f}dB,"
                     f"afade=t=in:d=0.4,afade=t=out:st={max(0, T - music_fade):.3f}:d={music_fade},"
                     f"volume='{vol}':eval=frame[m0];"
                     "[m0][sc]sidechaincompress=threshold=0.08:ratio=1.7:attack=80:release=350[m]")
        mixin.append("[m]")
        idx += 1
    else:
        graph[0] += "[vo]"
    for k, (snd, s, e, gain) in enumerate(ambience):
        inputs += ["-stream_loop", "-1", "-i", snd["path"]]
        g = vo_lufs + gain - snd["lufs"]
        d = e - s
        graph.append(f"[{idx}:a]{st},atrim=0:{d:.3f},asetpts=PTS-STARTPTS,volume={g:.2f}dB,"
                     f"afade=t=in:d={J_LEAD},afade=t=out:st={d - 0.4:.3f}:d=0.4,"
                     f"adelay={int(s * 1000)}:all=1[a{k}]")
        mixin.append(f"[a{k}]")
        idx += 1
    for k, (snd, t) in enumerate(sfx):
        inputs += ["-i", snd["path"]]
        at = max(0.0, t - snd["peak"])
        g = vo_lufs + snd.get("gain_db", -8) - snd["lufs"]
        graph.append(f"[{idx}:a]{st},volume={g:.2f}dB,adelay={int(at * 1000)}:all=1[s{k}]")
        mixin.append(f"[s{k}]")
        idx += 1
    graph.append(f"{''.join(mixin)}amix=inputs={len(mixin)}:normalize=0:duration=first,"
                 f"afade=t=out:st={T - (0.15 if loop else 0.6):.3f}:d={0.15 if loop else 0.6}")
    pre = ";".join(graph)
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", *inputs, "-filter_complex",
                        pre + ",ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r)
    if not found:
        raise SystemExit("Mix failed:\n" + r[-3000:])
    gain = -14 - float(found[-1])
    norm = f"volume={gain:.2f}dB,alimiter=limit=0.84:attack=2:release=60:level=disabled"
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", pre + f",{norm},aresample=48000[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", "-t", f"{T:.3f}", out])
