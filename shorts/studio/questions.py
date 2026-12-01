"""The viewer's questions: what a story of each archetype must answer before anyone can follow it.

Journalism's 5 Ws + H, adapted per genre (a sport story is asked different questions than a health
alert). They thread the whole newsroom: the research desks hunt for the answers, the fact desk
answers each one from sourced facts (or marks it unknown), the story editor assigns each answer to a
beat, the writer speaks it, and the cold viewer must be able to repeat it. A required question the
dossier answered but the script never told the viewer fails the comprehension gate. A question
flagged "figures" (who is affected and how many, how big) is only answered when the viewer also
hears or sees (on a stat card or generated graphic) every figure the fact desk's answer rests on - "11,000 participants" is not the answer when
the research also found 3.5 million spectators and 34.3 million TV viewers.
Each playbook carries its list in story.questions (so evolution can refine it); DEFAULT is the
fallback for playbooks written before questions existed.
"""
import re

DEFAULT = [
    {"id": "what", "ask": "What happened, in plain words?", "required": True},
    {"id": "where", "ask": "Where is this, and what is the thing involved?", "required": True},
    {"id": "why", "ask": "Why did it happen, or why now?", "required": True},
    {"id": "who", "ask": "Who is affected, and how many?", "required": True, "figures": True},
    {"id": "you", "ask": "What does it mean for me?", "required": True},
    {"id": "next", "ask": "What happens next, and what is still unknown?", "required": False},
]
ID = re.compile(r"^[a-z][a-z0-9_]{0,23}$")


def for_playbook(pb):
    return (pb or {}).get("story", {}).get("questions") or DEFAULT


def asks(questions):
    """Just the questions (what a viewer would wonder), without any answers."""
    return [{"id": q["id"], "ask": q["ask"]} for q in questions]


def brief(questions):
    """One line per question, for prompts."""
    return "\n".join(f"- {q['id']}: {q['ask']}{'' if q.get('required') else ' (if the facts allow)'}"
                     f"{' - with every number that shows its size' if q.get('figures') else ''}"
                     for q in questions)


def answered(dossier):
    """{question id: answer} for the questions the fact desk could answer from sourced facts."""
    return {a["id"]: a["answer"] for a in (dossier or {}).get("answers", []) if a.get("answer")}


def unanswered(questions, dossier, heard):
    """Required questions the dossier answers but the viewer did not hear answered."""
    known = answered(dossier)
    told = {a.get("id") for a in heard or [] if str(a.get("heard", "")).strip()}
    return [q["id"] for q in questions if q.get("required") and q["id"] in known and q["id"] not in told]


def _numbers(text):
    """Every number in text, whether written ("3.5 million") or spoken ("three point five million")."""
    from ..narration import _alignment_units
    text = str(text or "").lower()
    text = re.sub(r"(\d)\s*(k|m|bn|b)\b", lambda m: m[1] + " " + {"k": "thousand", "m": "million"}.get(m[2], "billion"),
                  text)
    text = re.sub(r"\band a (half|quarter)\b", lambda m: "point five" if m[1] == "half" else "point two five", text)
    text = re.sub(r"\bhalf an? (?=hundred|thousand|million|billion)", "zero point five ", text)
    text = re.sub(r"\ban? (?=hundred|thousand|million|billion)", "one ", text)
    text = re.sub(r"\b(hundred|thousand|million) and (?=[a-z]+\b)", r"\1 ", text)
    out = []
    for clause in re.split(r"[,;:.!?()\u2013\u2014]+(?=\s|$)", text):
        units = _alignment_units([{"text": t} for t in clause.split()])
        out += [float(u["word"]) for u in units if re.fullmatch(r"\d+(?:\.\d+)?", u["word"])]
    return out


def _said(figure, spoken):
    """A figure is said when one of its numbers is spoken (within rounding); a year alone does not count."""
    wanted = _numbers(figure)
    sizes = [n for n in wanted if not (n.is_integer() and 1800 <= n <= 2100)] or wanted
    return not sizes or any(abs(n - s) <= 0.05 * max(abs(n), 1) for n in sizes for s in spoken)


SHOWN = ("vo", "value", "label", "text")


def _told(script):
    """Everything the viewer hears or reads: narration plus on-screen cards and generated graphics."""
    parts = []
    for b in (script or {}).get("beats", []):
        parts += [str(b.get(k) or "") for k in SHOWN]
        graphic = b.get("graphic") or {}
        parts += [str(v) for item in graphic.get("items") or [] for v in (item.get(k) for k in ("display", "value", "label", "when"))]
        parts += [str(graphic.get(k) or "") for k in ("value", "label", "title")]
    return " . ".join(p for p in parts if p)


def unspoken_figures(questions, dossier, script):
    """{question id: [figure, ...]} for figure questions whose answer cites numbers the viewer never hears
    or sees (a figure on a stat card or generated graphic counts: a list of numbers reads better than it
    sounds)."""
    known = {a["id"]: a for a in (dossier or {}).get("answers", []) if a.get("answer")}
    facts = {f"F{i}": f for i, f in enumerate((dossier or {}).get("facts", []), 1)}
    spoken = _numbers(_told(script))
    out = {}
    for q in questions:
        if not (q.get("required") and q.get("figures") and q["id"] in known):
            continue
        figures = [facts[i]["figure"] for i in known[q["id"]].get("fact_ids", [])
                   if facts.get(i, {}).get("figure")]
        missing = [f for f in dict.fromkeys(figures) if not _said(f, spoken)]
        if missing:
            out[q["id"]] = missing
    return out


def validate(questions):
    """Return a problem string, or "" when the list is a usable question set."""
    if not isinstance(questions, list) or not 3 <= len(questions) <= 10:
        return "story.questions must be a list of 3-10 questions"
    ids = [q.get("id") if isinstance(q, dict) else None for q in questions]
    if len(set(ids)) != len(ids) or not all(isinstance(i, str) and ID.match(i) for i in ids):
        return "story.questions ids must be unique lower_snake_case"
    for q in questions:
        if not (isinstance(q.get("ask"), str) and 0 < len(q["ask"]) <= 200 and isinstance(q.get("required"), bool)):
            return "each story.questions item needs ask (<=200 chars) and required (bool)"
        if not isinstance(q.get("figures", False), bool):
            return "story.questions figures must be a bool"
    if not any(q["required"] for q in questions):
        return "story.questions needs at least one required question"
    return ""
