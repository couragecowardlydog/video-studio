"""Deterministic script checks shared by the writer loop, the critic and the QA gates."""
import re

from ...auto import _cue_ok

DIGITS = re.compile(r"\d")


def words(beats):
    return sum(len(b.get("vo", "").split()) for b in beats)


def lint(beats, word_range):
    """Return a list of concrete, fixable problems (empty list = clean)."""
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
    n = words(beats)
    lo, hi = word_range
    if not lo <= n <= hi:
        issues.append(f"script is {n} words; target {lo}-{hi}")
    for i, b in enumerate(beats):
        vo = b.get("vo", "")
        if not vo.strip():
            issues.append(f"beat {i}: empty vo")
        if DIGITS.search(vo):
            issues.append(f"beat {i}: write numbers as words in vo ('{vo[:40]}...')")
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
    return issues


def full_text(story_or_draft):
    beats = story_or_draft.get("beats", [])
    parts = [story_or_draft.get("title", ""), story_or_draft.get("description", "")]
    parts += [b.get(k, "") for b in beats for k in ("vo", "text", "label", "kicker")]
    return "\n".join(p for p in parts if p)
