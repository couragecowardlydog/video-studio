"""Edit decision list: beat lengths, shot cuts, word timings, punch-ins.

Cuts land VO_LEAD before each VO line (the voice arrives on a fresh picture). Inside a beat a shot
can start on a chosen word ("at": "phrase"), a beat can be a fast montage, and "emphasis" phrases
get a punch-in on the exact frame the word is spoken.
"""
import sys

from .core import END_TAIL, FPS, VO_DELAY, VO_LEAD, norm_word

READ_WPS = 3.3
MIN_DUR = {"hook": 3.2, "title": 2.8, "text": 3.6, "stat": 3.4, "chart": 4.0, "graphic": 3.6, "headline": 4.0,
           "end": 4.0}
MIN_SHOT = 15          # frames
MONTAGE_SHOT = 0.9     # seconds


def beat_seconds(b):
    if "duration" in b:
        return float(b["duration"])
    words = " ".join(str(b.get(k, "")) for k in ("kicker", "text", "value", "label", "cta")).split()
    return max(MIN_DUR[b["kind"]], 0.8 + len(words) / READ_WPS)


def find_phrase(tokens, phrase):
    """Index of the first token where `phrase` starts (normalized word match), or None."""
    want = [norm_word(w) for w in phrase.split() if norm_word(w)]
    if not want:
        return None
    have = [norm_word(t["text"]) for t in tokens]
    for i in range(len(have) - len(want) + 1):
        if have[i:i + len(want)] == want:
            return i, len(want)
    return None


def _shot_specs(b, n):
    """[(queries, at_phrase)] for each shot of a beat of n frames."""
    if b["kind"] in ("chart", "graphic"):
        return [(None, None)]
    shots = b.get("shots")
    if isinstance(shots, list):
        out = []
        for s in shots:
            s = {"query": s} if isinstance(s, str) else s
            out.append((s.get("queries") or [s["query"]], s.get("at")))
        return out
    qs = b["queries"]
    if b.get("montage"):
        count = max(2, round(n / FPS / MONTAGE_SHOT))
        return [([qs[k % len(qs)]], None) for k in range(count)]
    count = shots or (2 if n >= 4.2 * FPS else 1)
    return [(qs, None)] * count


def build(beats, vo=None, story=None):
    # Check if pacing layer is available for shot durations
    pacing_layer = None
    if story and "layers" in story and "pacing" in story["layers"]:
        pacing_layer = story["layers"]["pacing"]
    
    if vo:
        cuts = [0] + [round((t + VO_DELAY - VO_LEAD) * FPS) for t in vo["onsets"][1:]]
        cuts.append(round((vo["speech_end"] + VO_DELAY + END_TAIL) * FPS))
        lengths = [z - a for a, z in zip(cuts, cuts[1:])]
    else:
        # Use pacing layer durations if available, otherwise fall back to beat_seconds
        lengths = []
        shot_durations = pacing_layer.get("shot_durations", []) if pacing_layer else []
        for b in beats:
            if b["index"] < len(shot_durations):
                # Use duration from pacing layer
                duration = shot_durations[b["index"]]["duration"]
                lengths.append(round(duration * FPS))
            else:
                # Fall back to default calculation
                lengths.append(round(beat_seconds(b) * FPS))

    timeline, t = [], 0
    for b, n in zip(beats, lengths):
        tokens = []
        if vo:
            tokens = [{**tok, "s": tok["s"] + VO_DELAY, "e": tok["e"] + VO_DELAY}
                      for tok in vo["lines"][b["index"]]]
        for phrase in b["emphasis"]:
            hit = find_phrase(tokens, phrase)
            if hit is None:
                if vo:
                    sys.exit(f"Beat {b['index'] + 1}: emphasis '{phrase}' not found in the VO line")
                continue
            for k in range(hit[0], hit[0] + hit[1]):
                tokens[k]["em"] = True
            tokens[hit[0]]["punch"] = True

        specs = _shot_specs(b, n)
        # Agent-written stories pick cue words before narration timing exists: there, a cue that is
        # too tight is dropped (its shot is spread evenly) and surplus shots are trimmed, rather than
        # aborting the render. Hand-written stories keep the strict errors below.
        flexible = bool(story and story.get("flexible_cues"))
        if flexible:
            specs = specs[:max(1, n // MIN_SHOT)]
        # Cut points: words named with "at" are fixed; the rest are spread evenly between them.
        fixed = {}
        for k, (_, at) in enumerate(specs):
            if k and at:
                hit = find_phrase(tokens, at)
                if hit is None:
                    if vo:
                        sys.exit(f"Beat {b['index'] + 1}: shot cue '{at}' not found in the VO line")
                else:
                    fixed[k] = round((tokens[hit[0]]["s"] - VO_LEAD) * FPS) - t
        while True:
            bounds = [0] * (len(specs) + 1)
            bounds[-1] = n
            anchors = sorted([(0, 0), (len(specs), n)] + list(fixed.items()))
            for (ka, fa), (kb, fb) in zip(anchors, anchors[1:]):
                for k in range(ka, kb + 1):
                    bounds[k] = fixed.get(k, round(fa + (fb - fa) * (k - ka) / max(1, kb - ka)))
            if len(specs) == 2 and not fixed and not b.get("montage"):
                # Second cut after the card has finished revealing (~55%).
                bounds[1] = round(n * 0.55)
            tight = None
            for k in range(1, len(bounds)):
                if k in fixed and bounds[k] < bounds[k - 1] + MIN_SHOT:
                    if not flexible:
                        sys.exit(f"Beat {b['index'] + 1}: shot cue leaves less than {MIN_SHOT / FPS:.1f}s; "
                                 "remove a shot or choose a later cue")
                    tight = k
                    break
                bounds[k] = max(bounds[k], bounds[k - 1] + MIN_SHOT)
            if tight is not None:
                fixed.pop(tight)
            elif bounds[-1] > n and flexible and fixed:
                fixed.pop(max(fixed))
            else:
                break
        if bounds[-1] > n:
            sys.exit(f"Beat {b['index'] + 1}: too many shots for {n / FPS:.1f}s")

        shots = []
        for (qs, _), a, z in zip(specs, bounds, bounds[1:]):
            shots.append({"start": t + a, "frames": z - a, "queries": qs, "punch": None})
        for tok in tokens:
            if tok.get("punch"):
                f = round(tok["s"] * FPS) - 1
                for s in shots:
                    if s["start"] <= f < s["start"] + s["frames"] and s["punch"] is None:
                        s["punch"] = max(0, f - s["start"])
        timeline.append({"index": b["index"], "kind": b["kind"], "start": t, "frames": n,
                         "shots": shots, "tokens": tokens})
        t += n
    return timeline, t
