"""Narration: one TTS take, aligned to the script word by word, then pause-edited like a VO editor would.

align()       transcribes the take (faster-whisper), matches every script token of every beat's
              "vo" line to the transcript, and snaps each line onset to a real speech onset
              (end of a detected pause), because whisper's word starts drift.
edit_pauses() tightens dead air to `max_pause` and sets deliberate pauses (`pause_before`), then
              remaps every timestamp to the edited audio.
"""
import difflib
import hashlib
import json
import os
import re
import subprocess
import wave

import numpy as np

from . import ai
from .core import log, norm_word

SR = 16000
EDIT_SR = 48000
ALIGN_MODEL = "small.en"
_NUMBERS = dict(zip(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
    range(20)))
_NUMBERS.update(dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10))))
_SCALES = {"hundred": 100, "thousand": 1000, "million": 1000000, "billion": 1000000000}
_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
             "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}


class IncompleteNarration(SystemExit):
    def __init__(self, message, line_index, start, end):
        super().__init__(message)
        self.line_index, self.start, self.end = line_index, start, end


def _number(parts):
    total, current = 0.0, 0.0
    k = 0
    while k < len(parts):
        p = parts[k]
        if p == "point":
            digits = []
            k += 1
            while k < len(parts) and (parts[k].isdigit() or parts[k] in _NUMBERS and _NUMBERS[parts[k]] < 10):
                digits.append(str(_NUMBERS.get(parts[k], parts[k])))
                k += 1
            if not digits:
                raise ValueError("Decimal point without digits")
            current += float("0." + "".join(digits))
            continue
        if p in _SCALES:
            current = (current or 1) * _SCALES[p]
            if p != "hundred":
                total += current
                current = 0
        else:
            current += _NUMBERS[p] if p in _NUMBERS else float(p)
        k += 1
    return f"{total + current:.15g}"


def _alignment_units(words, spoken=False):
    """Canonical number/percentage spans, retaining their original token ownership."""
    parts = []
    for i, word in enumerate(words):
        text = word["w"] if spoken else word["text"]
        text = re.sub(r"(?<=\d),(?=\d)", "", text.lower()).replace("'", "").replace("’", "")
        terms = re.findall(r"(?:\d+(?:\.\d+)?|\.\d+)(?:st|nd|rd|th)?|[a-z]+|%", text)
        length = sum(map(len, terms))
        offset = 0
        for term in terms:
            part = {"word": term, "indices": [i]}
            if spoken:
                duration = word["e"] - word["s"]
                part.update(s=word["s"] + duration * offset / length,
                            e=word["s"] + duration * (offset + len(term)) / length)
            parts.append(part)
            offset += len(term)
    units, k = [], 0
    while k < len(parts):
        p = parts[k]
        name = p["word"]
        if name in _ORDINALS or re.fullmatch(r"\d+(st|nd|rd|th)", name):
            units.append({**p, "word": str(_ORDINALS[name]) if name in _ORDINALS else re.sub(r"\D", "", name)})
            k += 1
            continue
        j = k
        while j < len(parts) and (parts[j]["word"] in _NUMBERS or parts[j]["word"] in _SCALES
                                  or (parts[j]["word"] == "point" and j > k and j + 1 < len(parts)
                                      and (parts[j + 1]["word"].isdigit()
                                           or parts[j + 1]["word"] in _NUMBERS))
                                  or re.fullmatch(r"(?:\d+(\.\d+)?|\.\d+)", parts[j]["word"])):
            j += 1
        if j > k:
            number = _number([p["word"] for p in parts[k:j]])
            # ASR writes spoken currency as "$4.8 billion", not "four point eight billion dollars".
            if j < len(parts) and parts[j]["word"] == "dollars":
                j += 1
            unit = {"word": number,
                    "indices": list(dict.fromkeys(i for p in parts[k:j] for i in p["indices"]))}
            if spoken:
                unit.update(s=parts[k]["s"], e=parts[j - 1]["e"])
            units.append(unit)
            k = j
        else:
            units.append({**p, "word": "percent" if name == "%" else name})
            k += 1
    return units


def _sounds_alike(written, heard):
    """Loose spelling match for a word ASR respelled in the same slot (names, brands); never for numbers."""
    if written.replace(".", "").isdigit() or heard.replace(".", "").isdigit():
        return False
    return difflib.SequenceMatcher(None, written, heard).ratio() >= 0.5


def decode(path, sr=SR):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "f32le",
                          "-ac", "1", "-ar", str(sr), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def _transcribe(audio):
    from faster_whisper import WhisperModel
    model = WhisperModel(ALIGN_MODEL, device="cpu", compute_type="int8")
    segs, _ = model.transcribe(audio, word_timestamps=True, condition_on_previous_text=False)
    return [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)} for s in segs for w in s.words]


def _pauses(path, noise_db=-40, min_gap=0.25):
    log_ = subprocess.run(["ffmpeg", "-nostdin", "-i", path, "-af", f"silencedetect=noise={noise_db}dB:d={min_gap}",
                           "-f", "null", "-"], capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", log_)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log_)]
    return starts, ends


PERFORMANCE = """# Role
You are an award-winning documentary voice actor recording one take of a short-video narration.
You are performing a script, not having a conversation: never answer it, greet, comment, or add words.

# Delivery
Sound like a real person talking to one viewer, never like text-to-speech or an announcer.
Mean every line: think the thought, then say it. Vary pitch, energy and pace from line to line;
lean into the stressed words; let commas be small breaths, "..." a real held pause, "?" a genuine lift,
and land the final words of each sentence instead of trailing off. Natural breaths are welcome.

# Accuracy
Speak every word of the script exactly as written, in order, from the first word to the last,
including every number and the closing invitation. Nothing omitted, paraphrased, or added."""


def performance(cfg, lines, deliveries=None):
    """Vendor-neutral voice direction: role, overall direction, then line-by-line acting notes."""
    parts = [PERFORMANCE]
    if cfg.get("instructions", "").strip():
        parts.append("# Voice direction\n" + cfg["instructions"].strip())
    notes = []
    for i, (line, d) in enumerate(zip(lines, deliveries or [])):
        if not d:
            continue
        bits = [d.get("emotion", ""), d.get("pace", "") and f"{d['pace']} pace",
                d.get("stress") and "stress " + ", ".join(f'"{w}"' for w in d["stress"]), d.get("note", "")]
        opening = " ".join(line.split()[:6])
        notes.append(f'{i + 1}. "{opening}..." - ' + "; ".join(b for b in bits if b))
    if notes:
        parts.append("# Line-by-line direction\n" + "\n".join(notes))
    return "\n\n".join(parts)


def synthesize(lines, cfg, cache_dir, deliveries=None):
    """One TTS take of all VO lines via the `speech` AI role (cached by request content)."""
    speaker = ai.speech(cfg.get("model"))
    if cfg.get("provider") and cfg["provider"] != speaker.provider_name:
        raise SystemExit(f"narration.provider '{cfg['provider']}' differs from ai.json roles.speech "
                         f"('{speaker.provider_name}'); switch the speech role instead")
    body = {"model": speaker.model, "voice": cfg.get("voice", "cedar"),
            "input": "\n".join(lines),
            "instructions": performance(cfg, lines, deliveries),
            "response_format": "wav"}
    if "speed" in cfg:
        body["speed"] = cfg["speed"]
    # The OpenAI key format is kept so existing takes stay cached; other providers get their own key.
    key_body = body if speaker.provider_name == "openai" else {**body, "provider": speaker.provider_name}
    digest = hashlib.sha1(json.dumps(key_body, sort_keys=True).encode()).hexdigest()[:12]
    path = os.path.join(cache_dir, f"vo_{digest}.wav")
    if os.path.exists(path):
        return path
    directed = sum(1 for d in deliveries or [] if d)
    log(f"    TTS ({speaker.provider_name}:{body['model']}, voice={body['voice']}, {directed} directed lines)")
    try:
        result = speaker.speak(body["input"], voice=body["voice"], instructions=body["instructions"],
                               speed=body.get("speed"), format="wav")
    except ai.AIError as e:
        raise SystemExit(f"TTS failed: {e}")
    with open(path + ".part", "wb") as f:
        f.write(result.audio)
    os.replace(path + ".part", path)
    return path


def _transcript(path, cache_dir):
    digest = hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]
    cache = os.path.join(cache_dir, f"narration_{ALIGN_MODEL}_{digest}.json")
    if os.path.exists(cache):
        return json.load(open(cache))
    audio = decode(path)
    data = {"words": _transcribe(audio), "duration": len(audio) / SR}
    data["pause_starts"], data["pause_ends"] = _pauses(path)
    json.dump(data, open(cache, "w"), indent=1)
    return data


def repair_line(path, lines, cfg, cache_dir, error, deliveries=None):
    """One bounded pickup at inter-line gaps; the result must be transcribed/aligned again."""
    i = error.line_index
    log(f"    ! {error}; recording a pickup for line {i + 1}")
    pickup = synthesize([lines[i]], cfg, cache_dir, [(deliveries or [None] * len(lines))[i]])
    digest = hashlib.sha1(json.dumps([os.path.basename(path), os.path.basename(pickup),
                                     error.start, error.end]).encode()).hexdigest()[:12]
    out = os.path.join(cache_dir, f"vo_pickup_{digest}.wav")
    if not os.path.exists(out):
        original, replacement = decode(path, EDIT_SR), decode(pickup, EDIT_SR).copy()
        head = original[:int(error.start * EDIT_SR)].copy()
        tail = original[int(error.end * EDIT_SR):].copy()
        fade = int(0.008 * EDIT_SR)
        for segment, opening in ((head, False), (replacement, True), (replacement, False), (tail, True)):
            n = min(fade, len(segment))
            if n:
                if opening:
                    segment[:n] *= np.linspace(0, 1, n)
                else:
                    segment[-n:] *= np.linspace(1, 0, n)
        pcm = (np.clip(np.concatenate([head, replacement, tail]), -1, 1) * 32767).astype("<i2")
        with wave.open(out + ".part", "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(EDIT_SR)
            w.writeframes(pcm.tobytes())
        os.replace(out + ".part", out)
    return out


def _pair_pauses(starts, ends):
    out = []
    for s in starts:
        e = next((e for e in ends if e > s), None)
        if e is not None and not any(p[0] == s for p in out):
            out.append((max(0.0, s), e))
    return out


def align(path, lines, cache_dir):
    """Line onsets plus per-token times for every VO line.

    Returns {"onsets", "lines": [[{"text", "s", "e"}...]...], "speech_end", "duration", "pauses"}.
    """
    data = _transcript(path, cache_dir)
    words = data["words"]
    tokens, owner = [], []
    for i, line in enumerate(lines):
        row = []
        for tok in line.split():
            if norm_word(tok):
                row.append({"text": tok})
                owner.append((i, len(row) - 1))
        tokens.append(row)

    flat = [tok for row in tokens for tok in row]
    script_units = _alignment_units(flat)
    spoken_units = _alignment_units(words, spoken=True)
    match = {}
    sm = difflib.SequenceMatcher(None, [u["word"] for u in script_units],
                                [u["word"] for u in spoken_units], autojunk=False)
    pairs = []
    for op, a0, a1, b0, b1 in sm.get_opcodes():
        if op == "equal":
            pairs += zip(range(a0, a1), range(b0, b1))
        elif op == "replace" and a1 - a0 == b1 - b0 <= 3:
            # Proper names come back respelled ("Jrue Holiday" -> "Drew Holliday"); same slot, sounds alike.
            pairs += [(a, b) for a, b in zip(range(a0, a1), range(b0, b1))
                      if _sounds_alike(script_units[a]["word"], spoken_units[b]["word"])]
    for a, b in pairs:
        su, wu = script_units[a], spoken_units[b]
        weights = [max(1, len(flat[i]["text"])) for i in su["indices"]]
        offset = 0
        for si, weight in zip(su["indices"], weights):
            duration = wu["e"] - wu["s"]
            match[si] = {"s": wu["s"] + duration * offset / sum(weights),
                         "e": wu["s"] + duration * (offset + weight) / sum(weights),
                         "first": min(wu["indices"]), "last": max(wu["indices"]),
                         "timing": "transcribed" if len(weights) == 1 else "estimated"}
            offset += weight
    if not flat or len(match) / len(flat) < 0.75:
        raise SystemExit(f"Narration: unmatched script words; only {len(match)}/{len(flat)} "
                         "words match the audio; check the take.")
    for i, row in enumerate(tokens):
        indices = [si for si, (li, _) in enumerate(owner) if li == i]
        matched = [si for si in indices if si in match]
        missing = [si for si in indices if si not in match]
        edge = ([si for si in missing if si < min(matched) or si > max(matched)] if matched else indices)
        if not matched or len(matched) / len(indices) < 0.6 or len(edge) >= 2:
            text = " ".join(flat[si]["text"] for si in missing)
            message = (f"Narration: VO line {i + 1} has unmatched words ({text!r}); "
                       "regenerate/correct the narration or verify its transcript before rendering.")
            previous = [m["e"] for si, m in match.items() if owner[si][0] == i - 1]
            following = [m["s"] for si, m in match.items() if owner[si][0] == i + 1]
            if matched:
                pauses = _pair_pauses(data["pause_starts"], data["pause_ends"])

                def boundary(left, right):
                    spans = [(max(s, left), min(e, right)) for s, e in pauses
                             if min(e, right) - max(s, left) >= 0.04]
                    return sum(spans[-1]) / 2 if spans else None

                start = boundary(max(previous), match[min(matched)]["s"]) if previous else 0
                end = boundary(match[max(matched)]["e"], min(following)) if following else data["duration"]
                if start is not None and end is not None and end > start:
                    raise IncompleteNarration(message, i, start, end)
            raise SystemExit(message)
        if missing:
            log(f"    ! alignment line {i + 1}: estimating {' '.join(flat[si]['text'] for si in missing)!r}")
    first, last = [None] * len(lines), [None] * len(lines)
    for si, w in sorted(match.items()):
        li = owner[si][0]
        if first[li] is None:
            first[li] = w["first"]
        last[li] = w["last"]

    pauses = _pair_pauses(data["pause_starts"], data["pause_ends"])
    ends = [e for _, e in pauses]
    onsets, prev = [], -1.0
    for i, wi in enumerate(first):
        if wi is None:
            raise SystemExit(f"Narration: could not find VO line {i + 1} in the audio: {lines[i]!r}")
        ws = words[wi]["s"]
        # The line starts at the end of the pause between the previous line's last word and this
        # line's first word (whisper word starts can be ~0.5 s early).
        floor = max(prev, words[last[i - 1]]["s"] if i and last[i - 1] is not None else -1.0)
        cands = [e for e in ends if floor < e <= words[wi]["e"]]
        t = min(cands, key=lambda e: abs(e - ws)) if cands else ws
        if t <= prev:
            raise SystemExit(f"Narration: VO line {i + 1} is out of order: {lines[i]!r}")
        onsets.append(round(t, 3))
        prev = t

    last_word_end = words[-1]["e"] if words else data["duration"]
    tail = [s for s, _ in pauses if s >= last_word_end - 0.4]
    speech_end = min(tail) if tail else data["duration"]

    # Token times: matched tokens take whisper times; unmatched runs are spread across the gap.
    si = 0
    for i, row in enumerate(tokens):
        for tok in row:
            if si in match:
                w = match[si]
                tok["s"], tok["e"], tok["timing"] = w["s"], w["e"], w["timing"]
            si += 1
        start = onsets[i]
        if i + 1 < len(lines):
            last_end = max((tok["e"] for tok in row if "e" in tok), default=start)
            gaps = [s for s, _ in pauses if max(start, last_end - 0.1) < s < onsets[i + 1]]
            end = max(gaps) if gaps else onsets[i + 1] - 0.05
        else:
            end = speech_end
        row[0]["s"] = start
        for k, tok in enumerate(row[1:], 1):
            if "s" not in tok or "e" not in tok:
                continue
            left = max(start, row[k - 1].get("e", start))
            cands = [e for e in ends if left <= e <= tok["e"] and abs(e - tok["s"]) <= 0.6]
            if cands:
                snapped = min(cands, key=lambda e: abs(e - tok["s"]))
                if abs(snapped - tok["s"]) > 0.02:
                    tok["s"], tok["timing"] = snapped, "estimated"
        k = 0
        while k < len(row):
            if "e" in row[k] and "s" in row[k]:
                k += 1
                continue
            j = k
            while j < len(row) and "e" not in row[j]:
                j += 1
            left = row[k - 1]["e"] if k > 0 else start
            right = row[j]["s"] if j < len(row) else end
            step = max(0.05, right - left) / (j - k)
            for n in range(k, j):
                row[n].setdefault("s", round(left + (n - k) * step, 3))
                row[n]["e"] = round(left + (n - k + 1) * step, 3)
                row[n]["timing"] = "estimated"
            k = j
        for tok in row:
            tok["s"] = max(tok["s"], start)
        # Whisper word spans can overlap; a gap-filled word may then start after its successor.
        for k in range(1, len(row)):
            row[k]["s"] = max(row[k]["s"], round(row[k - 1]["s"] + 0.02, 3))
        end = max(end, row[-1]["s"] + 0.02) if row else end
        for k, tok in enumerate(row):
            next_start = row[k + 1]["s"] if k + 1 < len(row) else end
            tok["e"] = min(max(tok["e"], tok["s"] + 0.02), next_start)
            if tok["e"] <= tok["s"]:
                raise SystemExit(f"Narration: invalid timing for line {i + 1}, word {tok['text']!r}; "
                                 "check the transcript before rendering.")
    return {"onsets": onsets, "lines": tokens, "speech_end": round(speech_end, 3),
            "duration": data["duration"], "pauses": pauses,
            "matched_words": len(match), "total_words": len(flat)}


def edit_pauses(path, vo, max_pause, pause_before, cache_dir):
    """Tighten long gaps to `max_pause` and set deliberate pauses before chosen lines.

    pause_before: {line_index: seconds}. Returns (edited_wav, remapped vo).
    """
    edits = []
    first_s, speech_end = vo["onsets"][0], vo["speech_end"]
    claimed = set()
    for s, e in vo["pauses"]:
        if s <= first_s or e >= speech_end:
            continue
        nxt = next((i for i, t in enumerate(vo["onsets"]) if abs(t - e) < 0.05), None)
        target = pause_before.get(nxt, None) if nxt is not None else None
        if target is not None:
            claimed.add(nxt)
        elif e - s > max_pause:
            target = max_pause
        if target is not None and abs(target - (e - s)) > 0.02:
            edits.append((s, e, target))
    for i, target in pause_before.items():
        if i not in claimed and 0 < i < len(vo["onsets"]):
            t = vo["onsets"][i] - 0.02
            edits.append((t, t, target))
    edits.sort()

    # (a, b, delta): old times in [a, b) collapse to a; times >= b shift by delta.
    spans = []
    for s, e, target in edits:
        gap = e - s
        if target < gap:
            a, b = s + target * 0.45, e - target * 0.55
            spans.append((a, b, -(b - a)))
        else:
            p = s + gap * 0.45
            spans.append((p, p, target - gap))

    def remap(t):
        shift = 0.0
        for a, b, d in spans:
            if t >= b:
                shift += d
            elif t > a:
                return round(a + shift, 3)
        return round(t + shift, 3)

    digest = hashlib.sha1(json.dumps([os.path.basename(path), spans]).encode()).hexdigest()[:12]
    out = os.path.join(cache_dir, f"vo_edit_{digest}.wav")
    if not os.path.exists(out):
        audio = decode(path, EDIT_SR)
        pieces, pos = [], 0
        fade = int(0.008 * EDIT_SR)
        for a, b, d in spans:
            ia, ib = int(a * EDIT_SR), int(b * EDIT_SR)
            seg = audio[pos:ia].copy()
            if len(seg) > fade and pos > 0:
                seg[:fade] *= np.linspace(0, 1, fade)
            if len(seg) > fade:
                seg[-fade:] *= np.linspace(1, 0, fade)
            pieces.append(seg)
            if d > 0:
                pieces.append(np.zeros(int(d * EDIT_SR), np.float32))
            pos = ib
        tail = audio[pos:].copy()
        if len(tail) > fade and pos > 0:
            tail[:fade] *= np.linspace(0, 1, fade)
        pieces.append(tail)
        pcm = (np.clip(np.concatenate(pieces), -1, 1) * 32767).astype("<i2")
        with wave.open(out, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(EDIT_SR)
            w.writeframes(pcm.tobytes())

    new = {"onsets": [remap(t) for t in vo["onsets"]],
           "lines": [[{**tok, "s": remap(tok["s"]), "e": remap(tok["e"])} for tok in row] for row in vo["lines"]],
           "speech_end": remap(vo["speech_end"]), "duration": remap(vo["duration"]),
           "pauses": [(remap(s), remap(e)) for s, e in vo["pauses"]],
           "matched_words": vo.get("matched_words"), "total_words": vo.get("total_words"),
           "removed": round(-sum(d for _, _, d in spans if d < 0), 2),
           "added": round(sum(d for _, _, d in spans if d > 0), 2)}
    for i, row in enumerate(new["lines"]):
        if any(tok["s"] < 0 or tok["e"] <= tok["s"] or tok["e"] > new["duration"] for tok in row):
            raise SystemExit(f"Narration: pause edit invalidated word timings in line {i + 1}; check the take.")
    return out, new
