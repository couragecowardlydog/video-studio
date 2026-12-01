"""Retrospective: after every run, the post-mortem a newsroom holds. Turns the run's evidence into
lessons for each agent and names which agent caused each failure (blame drives prompt evolution)."""
import json

from . import Member, S, arr, enum, obj

AGENTS = ["showrunner", "researcher", "fact_desk", "story_editor", "writer", "critic", "cold_viewer", "sound",
          "director", "executive_producer"]
SEVERITIES = ["blocker", "major", "minor"]


class Retrospective(Member):
    key = "retrospective"
    title = "Retrospective"
    schema_name = "retrospective"

    def schema(self, **_):
        return obj(summary=S,
                   lessons=arr(obj(agent=enum(AGENTS), lesson=S, evidence=S, scope=enum(["archetype", "all"]))),
                   blame=arr(obj(agent=enum(AGENTS), failure=S, severity=enum(SEVERITIES))))

    def instructions(self, **_):
        return """You run the post-mortem of one short-video production, like a newsroom's morning review.
You get the run's evidence: the brief, the critic's scores and notes, the cold viewer's reading (what a
stranger understood and where they got lost), the quality gates, the executive producer's decisions
and their cost, and the outcome.

Return:
- lessons: 0-6 lessons, each for ONE agent, that would make that agent's next video better. A lesson is
  a concrete, reusable working rule grounded in this run's evidence ("open on where and when it happened:
  the cold viewer could not say where the parade was until beat 4"), never a generic virtue ("be
  clear"), never a fact about this story. evidence: the specific observation from this run.
  scope "all" when it holds for any story, "archetype" when it is about this kind of story.
  No lesson when the run gives no evidence for one.
- blame: for each failure or weakness in the evidence, the agent whose work caused it (not the one that
  reported it): confusion in the cold viewer's reading is the writer's or story editor's; an unsourced
  or wrong figure is the fact desk's or researcher's; a weak hook the writer's; footage that misses the
  words the director's; a wasted loop or a missed check the executive producer's.
- summary: two sentences on what decided this video's quality.

house_rules in the evidence are fixed and enforced by the tools. A lesson never contradicts them: when an
agent asked for something a house rule forbids (or killed a story for following one), that agent is to
blame and its lesson is to follow the house rule."""


def house_rules(m):
    from .writer import _sign_on_rule
    return [_sign_on_rule(m.get("host")),
            "Every claim is supported by the sourced research; the script passes lint before it is recorded."]


def evidence(m):
    """The compact run evidence the retrospective reads (no full research, to keep the context small)."""
    review, cold = m.get("review") or {}, m.get("cold_viewer") or {}
    return json.dumps({
        "status": m.get("status"), "reason": m.get("reason"),
        "house_rules": house_rules(m),
        "brief": {k: (m.get("brief") or {}).get(k) for k in ("topic", "archetype", "angle", "why_now")},
        "critic": {"weighted": review.get("weighted"), "scores": review.get("scores"),
                   "notes": [n.get("problem") for n in review.get("issues", [])][:10]},
        "cold_viewer": {k: cold.get(k) for k in ("understood", "retell", "confusion", "learned", "worth_following", "why")
                        if cold.get(k) is not None},
        "gates_failed": [f"{g['gate']}={g.get('value')}" for g in m.get("gates", []) if not g.get("ok", True)
                         and g.get("severity") == "block"],
        "writing_rounds": len(m.get("writing_attempts", [])),
        "footage_misses": (m.get("footage") or {}).get("misses", [])[:6],
        "producer": [{"tool": s["tool"], "why": s["why"][:160], "ok": s["ok"], "cost_usd": s["cost_usd"]}
                     for s in m.get("producer_log") or []][-40:],
        "producer_verdict": m.get("producer"), "cost_usd": m.get("cost_usd"),
        "script": [b.get("vo") for b in (m.get("script") or {}).get("beats", [])],
    }, ensure_ascii=False, default=str)[:24000]
