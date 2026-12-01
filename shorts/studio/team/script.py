"""Deterministic script checks shared by the writer loop, the critic and the QA gates."""
import re

from ...auto import _cue_ok
from .. import hosts

DIGITS = re.compile(r"\d")
WIRE = re.compile(r"\b(according to|reported|told|as of|update)\b", re.I)
MAX_WIRE_BEATS = 2
# Caveats read aloud and newsroom jargon: the dossier's scope notes are for the writer, not the listener.
STILTED = re.compile(r"\b(?:(?:aren't|are not|isn't|is not|not a|neither|nor) (?:a )?counts?\b"
                     r"|counts? of (?:people|visitors|travell?ers) affected|the reported (?:route|figure|total)"
                     r"|it remains to be seen|according to reports|in a statement|slated to)", re.I)


def words(beats):
    return sum(len(b.get("vo", "").split()) for b in beats)


def _norm(text):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", hosts.spoken(text).lower()).split())


def _first_sentence(text):
    return re.split(r"(?<=[.!?])\s+", text.strip(), maxsplit=1)[0]


def sign_on_issue(beats, host):
    """The host's one-line introduction must be spoken where configured, never as the opening line."""
    sign_on = (host or {}).get("sign_on") or {}
    placement = sign_on.get("placement", "off")
    if placement == "off" or not beats:
        return ""
    name, channel = _norm(host["name"]), _norm(host["channel"])
    if name in _norm(_first_sentence(beats[0].get("vo", ""))):
        return ("the first sentence is the host introduction: open with the story, then say "
                f"'{sign_on['line']}'")
    if placement == "after_hook":
        hook = beats[0].get("vo", "").strip()
        rest = hook[len(_first_sentence(hook)):]
        where = "right after the opening sentence (rest of the hook or the next beat)"
        text = rest + " " + (beats[1].get("vo", "") if len(beats) > 1 else "")
    else:
        where, text = "in the end beat", beats[-1].get("vo", "")
    said = _norm(text)
    if not (name in said and channel in said):
        return f"the host never introduces themselves {where}: add '{sign_on['line']}'"
    return ""


def lint(beats, word_range=None, facts=None, host=None):
    """Return a list of concrete, fixable problems (empty list = clean).

    word_range: optional explicit word window (None = no length check; the story sets its length).
    facts: dossier fact ids; when given, stat beats must cite one and every cited id must exist.
    host: when it carries a sign_on placement, the spoken introduction is checked.
    """
    issues = []
    if not beats:
        return ["script has no beats"]
    if beats[0].get("kind") != "hook":
        issues.append("first beat must be the hook")
    if beats[-1].get("kind") != "end":
        issues.append("last beat must be the end beat")
    turns = sum(1 for b in beats if b.get("turn"))
    if turns != 1:
        issues.append(f"exactly one beat must have turn=true (found {turns})")
    if word_range:
        n, (lo, hi) = words(beats), word_range
        if not lo <= n <= hi:
            issues.append(f"script is {n} words; target {lo}-{hi}")
    for i, b in enumerate(beats):
        vo = b.get("vo", "")
        if not vo.strip():
            issues.append(f"beat {i}: empty vo")
        if DIGITS.search(vo):
            issues.append(f"beat {i}: write numbers as words in vo ('{vo[:40]}...')")
        stilted = STILTED.search(vo)
        if stilted:
            issues.append(f"beat {i}: '{stilted[0]}' reads a scope note or newsroom jargon aloud; say the fact "
                          "plainly within its scope and drop the disclaimer")
        for cue in ("value_cue", "highlight_cue", "cta_cue"):
            if b.get(cue) and not _cue_ok(b[cue], vo):
                issues.append(f"beat {i}: {cue} '{b[cue]}' is not spoken verbatim in vo")
        for e in b.get("emphasis", []):
            if e and not _cue_ok(e, vo):
                issues.append(f"beat {i}: emphasis '{e}' is not spoken verbatim in vo")
        if b.get("kind") == "stat" and not b.get("value"):
            issues.append(f"beat {i}: stat beat needs a value")
        if b.get("kind") == "headline" and not (b.get("source") and b.get("text")):
            issues.append(f"beat {i}: headline beat needs source and text")
        if facts is not None:
            unknown = [f for f in b.get("fact_ids", []) if f not in facts]
            if unknown:
                issues.append(f"beat {i}: cites fact ids not in the dossier {unknown}")
            if b.get("kind") == "stat" and not b.get("fact_ids"):
                issues.append(f"beat {i}: stat beat must cite the dossier fact its number comes from")
    wire = [i for i, b in enumerate(beats) if WIRE.search(b.get("vo", ""))]
    if len(wire) > MAX_WIRE_BEATS:
        issues.append(f"beats {wire} narrate who reported what ('according to', 'reported', 'update'): tell the "
                      f"story itself, name a source in voice at most {MAX_WIRE_BEATS} times and let on-screen "
                      "labels carry the rest")
    sign_on = sign_on_issue(beats, host)
    if sign_on:
        issues.append(sign_on)
    return issues


def full_text(story_or_draft):
    beats = story_or_draft.get("beats", [])
    parts = [story_or_draft.get("title", ""), story_or_draft.get("description", "")]
    parts += [b.get(k, "") for b in beats for k in ("vo", "text", "label", "kicker")]
    return "\n".join(p for p in parts if p)
