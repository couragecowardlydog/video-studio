def prepare(tpl):
    bloc, chamber = tpl.items
    counts = (bloc["value"], chamber["value"])
    if (any(isinstance(n, bool) or n not in range(1, 101) for n in counts)
            or counts[0] > counts[1]):
        raise ValueError("seat share needs whole counts with 1 <= bloc <= total <= 100")

    # Resolve narration markers first; example offsets are only fallbacks.
    # Keep late cues within the sampled frames and preserve reveal order.
    last_frame = tpl.duration * max(0, tpl.frames - 1) / max(1, tpl.frames)
    scale = min(1.0, tpl.duration / 3)
    bloc_at = max(0, min(last_frame, tpl.cue(bloc, bloc.get("at", 0.5 * scale))))
    total_at = max(bloc_at, min(last_frame, tpl.cue(chamber, chamber.get("at", 1.5 * scale))))
    share = {"cue": chamber.get("share_cue", "")}
    share_at = max(total_at, min(last_frame, tpl.cue(share, chamber.get("share_at", 2.5 * scale))))

    return {
        "data": {
            "note": "Hypothetical illustration — not actual Lok Sabha seats",
            "items": [{**bloc, "at": bloc_at}, {**chamber, "at": total_at, "share_at": share_at}],
        },
        "assets": {},
        "settled": share_at,
    }
