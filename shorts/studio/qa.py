"""Quality gates. A run is deliverable only if every `block` gate passes. All values are measured.

Script gates run before any money is spent on TTS/rendering; media gates run on the actual file.
"""
import json
import os

from .. import ai
from . import length, plugins
from .team.cold_viewer import clear
from .team.critic import blockers
from .team.script import full_text, lint, words


def gate(name, ok, value=None, threshold=None, severity="block", detail=""):
    return {"gate": name, "ok": bool(ok), "value": value, "threshold": threshold, "severity": severity,
            "detail": detail}


def script_gates(draft, review, playbook, min_score, word_range=None, arbitration_band=0.0, cold_viewer=None,
                 facts=None, host=None):
    problems = lint(draft.get("beats", []), word_range, facts, host)
    out = [
        gate("script.lint", not problems, len(problems), 0, detail="; ".join(problems[:5])),
        gate("script.words", True, words(draft.get("beats", [])), None, severity="warn",
             detail="no length limit: the story sets its own length"),
        _critic_gate(review, min_score, arbitration_band),
        gate("script.blockers", not blockers(review), len(blockers(review)), 0,
             detail="; ".join(i["problem"] for i in blockers(review))[:300]),
        gate("script.factuality", not review.get("unsupported_claims"), len(review.get("unsupported_claims", [])), 0,
             detail="; ".join(review.get("unsupported_claims", [])[:3])),
        gate("script.cold_viewer",
             cold_viewer_passes(cold_viewer),
             (cold_viewer or {}).get("retell"),
             "plain retell + clear hook + resolved ending + a number with scale + the viewer's questions answered"
             " with their numbers",
             detail=(_unanswered_note(cold_viewer) or (cold_viewer or {}).get("confusion")
                     or (cold_viewer or {}).get("why") or "cold-viewer check missing")[:300]),
    ]
    try:
        m = ai.moderator().moderate(full_text(draft))
        out.append(gate("script.moderation", not m.flagged, m.categories, [], detail=", ".join(m.categories)))
    except ai.Unsupported:
        out.append(gate("script.moderation", True, "unsupported", None, severity="warn"))
    except ai.AIError as e:
        out.append(gate("script.moderation", False, "error", None, severity="warn", detail=str(e)[:200]))
    return out


def cold_viewer_passes(result):
    return bool(clear(result) and not result.get("unanswered") and not result.get("unspoken_figures"))


def _unanswered_note(result):
    missing = (result or {}).get("unanswered")
    figures = (result or {}).get("unspoken_figures") or {}
    notes = [f"the script never answers the viewer's questions: {', '.join(missing)}"] if missing else []
    notes += [f"'{q}' leaves out the researched numbers {', '.join(f)}" for q, f in figures.items()]
    return "; ".join(notes)


def _critic_gate(review, min_score, band):
    """Pass at the bar, or just under it when the producer broke a writer/critic deadlock with "ship"."""
    ruling = review.get("arbitration") or {}
    if review["weighted"] >= min_score:
        return gate("script.critic_score", True, review["weighted"], min_score)
    shipped = (ruling.get("decision") == "ship" and review["weighted"] >= min_score - band
               and review["scores"].get("factuality", 0) >= 7)
    return gate("script.critic_score", shipped, review["weighted"], min_score,
                detail=f"producer {ruling['decision']}: {ruling.get('reason', '')}" if ruling else "")


def alignment_ratio(build_dir):
    path = os.path.join(build_dir or "", "alignment.json")
    if not os.path.exists(path):
        return None
    a = plugins.read_json(path)
    return a["matched_words"] / max(1, a["total_words"])


def media_gates(report, build_dir=None):
    g = plugins.config()["gates"]
    fit = length.platform_fit(report.duration_s)
    ratio = alignment_ratio(build_dir)
    return [
        gate("media.exists", report.exists),
        gate("media.has_video", report.has_video),
        gate("media.has_audio", report.has_audio, detail="no audio stream: video would ship silent"),
        gate("media.audio_level", report.audio_mean_db >= g["min_audio_mean_db"], round(report.audio_mean_db, 1),
             g["min_audio_mean_db"], detail="mean volume (dB)"),
        gate("media.silence", report.silent_ratio <= g["max_silent_ratio"], round(report.silent_ratio, 3),
             g["max_silent_ratio"], detail="fraction of runtime below -45 dB"),
        # Advisory only: the story sets the length; this records where the file can be uploaded as-is.
        gate("media.duration", not (fit["too_long"] or fit["too_short"]), round(report.duration_s, 2),
             fit["fits"], severity="warn", detail=length.fit_note(report.duration_s)),
        gate("media.resolution", (report.width, report.height) == (g["width"], g["height"]),
             f"{report.width}x{report.height}", f"{g['width']}x{g['height']}"),
        gate("media.black_frames", report.black_ratio <= g["max_black_ratio"], round(report.black_ratio, 3),
             g["max_black_ratio"]),
        gate("media.narration_alignment", ratio is not None and ratio >= g["min_alignment_ratio"],
             None if ratio is None else round(ratio, 3), g["min_alignment_ratio"],
             detail="share of script words found in the narration audio"),
    ]


def footage(build_dir):
    """Footage-judge results from the render's timeline: every judged shot, and the misses below the bar."""
    path = os.path.join(build_dir or "", "timeline.json")
    if not os.path.exists(path):
        return None
    shots = [s for tl in plugins.read_json(path) for s in tl["shots"] if s.get("clip")]
    fits = [s["fit"] for s in shots if s.get("fit") is not None]
    bar = plugins.config()["gates"]["min_footage_fit"]
    misses = list({s.get("query"): {"query": s.get("query"), "fit": s["fit"], "why": s.get("why")} for s in shots
                   if s.get("fit") is not None and s["fit"] < bar}.values())
    return {"shots": len(shots), "judged": len(fits), "mean_fit": round(sum(fits) / len(fits), 2) if fits else None,
            "min_fit": min(fits) if fits else None, "misses": misses}


def footage_gate(summary):
    """Non-blocking: off-topic footage is recorded for the director to learn from, never held back."""
    bar = plugins.config()["gates"]["min_footage_fit"]
    if not summary or not summary["judged"]:
        return gate("footage.relevance", True, "not judged", bar, severity="warn",
                    detail="vision judge unavailable; clips were picked by title words")
    return gate("footage.relevance", not summary["misses"], summary["min_fit"], bar, severity="warn",
                detail="; ".join(f"'{x['query']}' fit {x['fit']}: {x['why']}" for x in summary["misses"])[:300])


def warnings(gates):
    return [x for x in gates if not x["ok"] and x["severity"] == "warn"]


def passed(gates):
    return all(x["ok"] for x in gates if x["severity"] == "block")


def failures(gates):
    return [x for x in gates if not x["ok"] and x["severity"] == "block"]
