"""Read-only learning tool: what the studio already learned, before writing a new lesson."""
import re

from .. import lessons, pages

TOOL = {"name": "search_lessons",
        "description": ("Search the lessons the studio already learned for an agent (active and retired, with their "
                        "weight from later results), so a new lesson does not repeat or contradict a proven one. "
                        "Read-only."),
        "parameters": {"type": "object", "additionalProperties": False, "required": ["agent", "query"],
                       "properties": {"agent": {"type": "string", "description": "agent key, e.g. writer; \"\" = any"},
                                      "query": {"type": "string", "description": "words to look for"}}}}


def _words(text):
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 2}


def run(args):
    q, agent, page = _words(args.get("query")), args.get("agent") or "", pages.current()
    st = lessons.state()
    hits = []
    for x in lessons.all_lessons():
        if (agent and x["agent"] != agent) or (x.get("page") or None) not in (None, page):
            continue
        overlap = len(q & _words(x["lesson"])) if q else 1
        if overlap:
            s = st.get(x["id"], {})
            hits.append((overlap, x["at"], {"id": x["id"], "agent": x["agent"], "lesson": x["lesson"][:400],
                                            "scope": x.get("scope"), "status": s.get("status", "active"),
                                            "weight": s.get("weight"), "shown_in_runs": s.get("n", 0)}))
    hits.sort(key=lambda h: (h[0], h[1]), reverse=True)
    return {"lessons": [h[2] for h in hits[:10]]}
