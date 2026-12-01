"""Rundown: a daily edition told the way a news bulletin is - the open, a lead, quick hits, the close.

Each edition names its own segments (editions.py): the lead's parts (the morning's "by the numbers", the evening's
"what changed today" and "why it matters") and an optional kicker - a human-interest story after the quick hits,
the top headline of the edition's kicker search.

The lead is researched like any story. The quick hits are the top headlines of the edition's other news
searches, told only as their outlet reported them: each one enters the dossier as a "reported" fact, so the
writer cites it like any other and the script never says more than the headline did. After the cut, every
beat is assigned to a story (0 = the open and the close, 1 = the lead, 2.. = the quick hits) from the facts
it cites; the render draws the story's strap and counter from that (shorts/graphics/news.py).
"""
import datetime
import re

from . import plugins

STRAP_WORDS = 6
DAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")       # not strftime: the locale must not matter
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
OVERLAP = 0.4           # share of a headline's words also in the lead (or an earlier hit): the same story


def config():
    """The current edition's rundown settings, or None when this run is not a rundown."""
    edition = plugins.config().get("edition") or {}
    return edition.get("rundown") or None


def _words(text):
    return {w for w in re.findall(r"[a-z0-9']+", str(text).lower()) if len(w) > 3}


def _same(words, other):
    return bool(words) and len(words & other) / len(words) > OVERLAP


def headline(title, source=""):
    """A headline without its outlet tail ("Eggs recalled in 12 states - CBS News" -> "Eggs recalled...")."""
    title = str(title).strip()
    for sep in (" - ", " | ", " — "):
        head, _, tail = title.rpartition(sep)
        if head and (not source or tail.strip().lower() == str(source).strip().lower()):
            return head.strip()
    return title


def pick(candidates, by_id, brief, n, kicker=None):
    """Up to n quick hits, the top headline of each other news search; none about the lead or each other.
    kicker: the search the human-interest kicker comes from; its top fresh headline is told last ("kicker": True)."""
    lead_ids = set(brief.get("headline_ids") or [])
    lead = _words(" ".join([brief.get("topic", "")] + [by_id[i]["title"] for i in lead_ids if i in by_id]))
    hits, taken = [], []

    def first(c):
        for h in c.get("headlines", []):
            title = headline(h.get("title", ""), h.get("source", ""))
            words = _words(title)
            if h["id"] in lead_ids or not words or _same(words, lead) or any(_same(words, t) for t in taken):
                continue
            taken.append(words)
            return {"n": len(hits) + 2, "title": title, "source": h.get("source", ""), "date": h.get("date", "")}
        return None

    others = [c for c in candidates if c.get("topic") != brief.get("topic")]
    for c in others:
        if len(hits) >= n:
            break
        if c.get("topic") != kicker and (hit := first(c)):
            hits.append(hit)
    for c in others:
        if kicker and c.get("topic") == kicker and (hit := first(c)):
            hits.append({**hit, "kicker": True})
            break
    return hits


def add_facts(dossier, hits):
    """The dossier with one "reported" fact per quick hit (replacing any from an earlier pass)."""
    facts = [f for f in dossier.get("facts", []) if not f.get("quick_hit")]
    for h in hits:
        facts.append({"id": f"F{len(facts) + 1}", "claim": f"{h['source'] or 'News reports'} reports: {h['title']}",
                      "figure": "", "comparison": "", "kind": "context", "source": h["source"], "url": "",
                      "date": h["date"], "confidence": "reported", "quick_hit": h["n"],
                      **({"kicker": True} if h.get("kicker") else {})})
    return {**dossier, "facts": facts}


def outline(cfg):
    """The story editor's running order for an edition's rundown, built from its segments (editions.py)."""
    lead = "".join(f"\n     - {part}" for part in cfg.get("lead") or []) or \
        "\n     - what happened, what it means for the viewer, the one number that gives it scale"
    steps = ["the open (2-4 s): the hook - the lead's news in one line, said like a newsreader opening the bulletin",
             "the LEAD (about half the runtime), the full treatment of the brief's topic, in these beats:" + lead,
             "the quick hits, the brief.rundown items without \"kicker\", in order: one beat each (6-10 s), told "
             "only as its outlet reported it, attributed once (vary where the attribution sits, never the same "
             "opening twice) - cite the dossier fact whose claim is that headline in fact_ids; never add a detail "
             "the headline does not give"]
    if cfg.get("kicker"):
        steps.append("the KICKER (8-12 s): the brief.rundown item marked \"kicker\" - a human-interest story to end "
                     "the day on, told warmly but only as its outlet reported it, citing its headline fact; when "
                     "brief.rundown has no kicker, leave this out")
    steps.append(f"the close (5-8 s): {cfg.get('close') or 'what to watch next'}, from the dossier, then the sign-off.")
    return "\n".join(f"  {i}. {step}" for i, step in enumerate(steps, 1))


def assign(beats, facts):
    """Beats with "story": 0 for the open (first beat) and the close (a last beat citing no quick hit),
    the quick hit a beat cites, else the story running so far (the lead once facts are cited)."""
    hit_of = {f["id"]: f["quick_hit"] for f in facts if f.get("quick_hit")}
    out, current = [], 0
    for i, b in enumerate(beats):
        cited = [hit_of[f] for f in b.get("fact_ids", []) if f in hit_of]
        if cited:
            current = max(current, *cited)
        elif i > 0 and current == 0:
            current = 1
        n = current
        if i == 0 or (i == len(beats) - 1 and not cited and (b["kind"] == "end" or b.get("section") == "ending")):
            n = 0
        out.append({**b, "story": n})
    return out


def strap(text, words=STRAP_WORDS):
    text = re.sub(r"\s+", " ", str(text)).strip().rstrip(".")
    parts = text.split()
    return " ".join(parts[:words]).rstrip(",;:") if len(parts) > words else text


def _strap_for(n, given, hits, brief):
    """The strap for story n (its number before renumbering: straps align with brief.rundown, kept or not):
    the story editor's, else the lead's topic / the quick hit's headline."""
    if n - 1 < len(given):
        return given[n - 1]
    if n == 1:
        return strap(brief.get("topic", ""))
    return strap(hits[n]["title"]) if n in hits else ""


def dateline(day):
    """"TUE, DEC 2" for the edition's date (ISO string or date)."""
    if isinstance(day, str):
        day = datetime.date.fromisoformat(day)
    return f"{DAYS[day.weekday()]}, {MONTHS[day.month - 1]} {day.day}"


def finish(edition, beats, treatment, brief):
    """(beats, story fields) for story.json: stories renumbered 1..k in the order told (a quick hit the
    script left out leaves no gap in the counter), one strap per story, the theme and the rail's text."""
    told = sorted({b["story"] for b in beats if b.get("story")})
    given = [strap(s) for s in (treatment or {}).get("straps") or [] if str(s).strip()]
    hits = {h["n"]: h for h in brief.get("rundown") or []}
    renumber = {n: i for i, n in enumerate(told, 1)}
    beats = [{**b, "story": renumber.get(b.get("story"), 0)} for b in beats] if told else beats
    return beats, {"theme": edition.get("theme"),
                   "edition": {"slug": edition.get("slug"), "label": edition.get("label") or edition.get("name", ""),
                               "dateline": dateline(edition["date"]) if edition.get("date") else "",
                               "stories": [_strap_for(n, given, hits, brief) for n in told]}}
