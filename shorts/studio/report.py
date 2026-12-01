"""Human-readable run report (report.md) written next to run.json and trace.jsonl."""
import json
import os

from .. import telemetry


def write_report(m, run_dir):
    brief, pb, review = m.get("brief") or {}, m.get("playbook") or {}, m.get("review") or {}
    lines = [f"# Studio run {m['run_id']}", "",
             f"**Status:** {m['status']}" + (f": {m['reason']}" if m.get("reason") else ""),
             f"**Cost:** ${m.get('cost_usd', 0):.4f} over {m.get('ai_calls', 0)} AI calls  ",
             f"**Topic:** {brief.get('topic', '-')} | **Archetype:** {pb.get('archetype', '-')} "
             f"v{pb.get('version', '-')} ({pb.get('slot', '-')})  ",
             f"**Angle:** {brief.get('angle', '-')}  ",
             f"**Video:** {m.get('video') or '-'}  ", f"**Story:** {m.get('story_path') or '-'}", ""]
    if m.get("producer_log"):
        ep = m.get("producer") or {}
        lines += ["## Executive producer", "",
                  f"**Verdict:** {ep.get('verdict', '(none)')} - {ep.get('reason', '')}  ",
                  f"{len(m['producer_log'])} tool calls over {ep.get('sessions', '-')} session(s); "
                  "full reasons in decisions.md", "",
                  "| # | tool | why | result | $ |", "|---|---|---|---|---|"]
        for s in m["producer_log"]:
            res = s["result"]
            outcome = ("ok" if s["ok"] else (res.get("problem") or res.get("error") or "failed")).replace("|", "/")
            lines.append(f"| {s['step']} | {s['tool']} | {s['why'][:90].replace('|', '/')} | {outcome[:90]} "
                         f"| {s['cost_usd']:.4f} |")
        lines.append("")
    if m.get("writing_attempts"):
        lines += ["## Writing", "", "| draft | weighted | lint | unsupported |", "|---|---|---|---|"]
        lines += [f"| {a['attempt']} | {a['weighted']:.2f} | {a['lint']} | {a['unsupported']} |"
                  for a in m["writing_attempts"]]
        if review.get("scores"):
            lines += ["", "Final scores: " + ", ".join(f"{k} {v}" for k, v in review["scores"].items())]
        if review.get("summary"):
            lines += ["", f"Critic: {review['summary']}"]
        room = m.get("negotiation") or {}
        if room:
            lines += ["", f"Writers' room: **{room['result']}** after {room['revisions']} revision(s)"]
            for t in room.get("transcript", []):
                lines.append(f"- round {t['round']} (gain {t['gain']:+.2f}), angle: {t['angle'] or '-'}")
                lines += [f"  - writer {r['decision']} {r['id']}: {r['reason']}" for r in t["responses"]
                          if r["decision"] == "push_back"]
                lines += [f"  - critic {r['decision']} {r['id']}: {r['reason']}" for r in t["rulings"]]
            if room.get("arbitration"):
                a = room["arbitration"]
                lines.append(f"- producer: **{a['decision']}** - {a['reason']} (impact: {a.get('expected_impact', '')})")
        lines.append("")
    if m.get("host"):
        host = m["host"]
        lines += ["## Host", "", f"**{host['name']}** — {host['role']} for {host['channel']}  ",
                  f"Cold-viewer retell: {(m.get('cold_viewer') or {}).get('retell', 'not available')}", ""]
    t = m.get("treatment")
    if t:
        lines += ["## Treatment", "", f"**{t.get('logline', '')}**  ", f"Question: {t.get('central_question', '')}  ",
                  f"Why follow: {t.get('subscribe_promise', '')}  ",
                  f"Runtime: {t.get('runtime_s')}s — {t.get('runtime_reason', '')}", "",
                  "| # | purpose | point | facts | s |", "|---|---|---|---|---|"]
        lines += [f"| {i} | {b.get('purpose', '')} | {b.get('point', '')} | {', '.join(b.get('fact_ids') or [])} "
                  f"| {b.get('seconds', '')} |" for i, b in enumerate(t.get("beats", []))]
        lines.append("")
    cv = m.get("cold_viewer") or {}
    if "worth_following" in cv:
        lines += [f"Cold viewer learned: {cv.get('learned', '')}  ",
                  f"Worth following: {'yes' if cv.get('worth_following') else 'no'} — {cv.get('why', '')}", ""]
    dossier_answers = {a["id"]: a for a in ((m.get("research") or {}).get("dossier") or {}).get("answers", [])}
    if dossier_answers or cv.get("answers"):
        heard = {a.get("id"): a.get("heard", "") for a in cv.get("answers") or []}
        missing = set(cv.get("unanswered") or [])
        figures = cv.get("unspoken_figures") or {}
        lines += ["## Viewer questions", "", f"Presenter heard as: {cv.get('presenter') or '(not said)'}", "",
                  "| question | researched answer | facts | cold viewer heard |", "|---|---|---|---|"]
        for qid in list(dossier_answers) + [q for q in heard if q not in dossier_answers]:
            a = dossier_answers.get(qid, {})
            said = heard.get(qid) or ("**MISSING**" if qid in missing else "—")
            if figures.get(qid):
                said += f" — **numbers neither said nor shown: {', '.join(figures[qid])}**"
            lines.append(f"| {qid} | {a.get('answer') or '(unknown)'} | {', '.join(a.get('fact_ids') or [])} "
                         f"| {said} |")
        lines.append("")
        connections = ((m.get("research") or {}).get("dossier") or {}).get("connections") or []
        if connections:
            lines += ["Connections (the dots the story joins):", ""] + [f"- {c}" for c in connections] + [""]
    vt = m.get("voice_track")
    if vt:
        lines += ["## Voice track", "", f"Recorded before the picture edit: {vt.get('seconds')}s; per beat "
                  + ", ".join(f"{x:.1f}" for x in vt.get("beat_seconds", [])), ""]
    dossier = (m.get("research") or {}).get("dossier")
    if dossier:
        lines += ["## Fact dossier", "", "| id | claim | figure | source | confidence |", "|---|---|---|---|---|"]
        lines += [f"| {f['id']} | {f.get('claim', '')} | {f.get('figure', '')} | {f.get('source', '')} "
                  f"| {f.get('confidence', '')} |" for f in dossier.get("facts", [])]
        lines.append("")
    if m.get("research"):
        lines += ["## Research", "", m["research"].get("answer", "")]
        lines += [f"- [{s['title']}]({s['url']})" for s in m["research"].get("sources", [])]
        lines.append("")
    if m.get("gates"):
        lines += ["## Gates", "", "| gate | result | value | threshold |", "|---|---|---|---|"]
        lines += [f"| {g['gate']} | {'PASS' if g['ok'] else ('FAIL' if g['severity'] == 'block' else 'warn')} | "
                  f"{json.dumps(g['value'], default=str)} | {json.dumps(g['threshold'], default=str)} |"
                  for g in m["gates"]]
        lines.append("")
    fs = m.get("footage")
    if fs:
        lines += ["## Footage", "", f"{fs['judged']}/{fs['shots']} shots judged from preview frames; "
                  f"mean fit {fs['mean_fit']}, lowest {fs['min_fit']} (0-10)."]
        lines += [f"- off-topic: '{x['query']}' fit {x['fit']} - {x['why']}" for x in fs["misses"]]
        lines.append("")
    lines += ["## Spans", "", "| span | status | seconds | cost $ | calls |", "|---|---|---|---|---|"]
    for sp in telemetry.load_trace(run_dir):
        lines.append(f"| {sp['name']} | {sp['status']} | {sp['duration_s']} | {sp['cost_usd']:.4f} | {sp['ai_calls']} |")
    if m.get("graphics") or m.get("graphic_requests"):
        lines += ["", "## Generated graphics", "", f"Used: {', '.join(m.get('graphics') or []) or 'none'}"]
        lines += [f"- requested `{r.get('name')}` (beat {r.get('beat')}): {r.get('purpose', '')}"
                  for r in m.get("graphic_requests") or []]
        lines += [f"- built this run: `{b['name']}` {b['status']}"
                  + (f" -> {', '.join(b['templates'])}" if b.get("templates") else "")
                  + (f" [scout: {b['decision']}]" if b.get("decision") else "")
                  + f" (engineer ${b.get('cost_usd') or 0:.4f}, patch `{b.get('patch') or '-'}`, separate trace)"
                  + (f": {b['reason']}" if b.get("reason") else "")
                  for b in m.get("template_builds") or []]
    if m.get("specialists_consulted") or m.get("tool_builds"):
        lines += ["", "## Team changes this run", ""]
        lines += [f"- specialist consulted: `{s}`" for s in m.get("specialists_consulted") or []]
        lines += [f"- tool `{t['name']}`: {t['decision']} -> {t['status']}" + (f" ({t['reason']})" if t.get("reason") else "")
                  for t in m.get("tool_builds") or []]
    retro = m.get("retrospective")
    if retro:
        lines += ["", "## Retrospective", "", retro.get("summary", "")]
        lines += [f"- blame `{b['agent']}` ({b['severity']}): {b['failure']}" for b in retro.get("blame", [])]
        lines += [f"- lesson for `{x['agent']}`: {x['lesson']}" for x in retro.get("lessons", [])]
    versions = m.get("agent_versions") or {}
    if versions:
        lines += ["", "## Agent versions", "", ", ".join(f"{k} v{v['version']}" + (f" ({v['slot']})" if v["slot"] != "champion" else "")
                                                for k, v in versions.items())]
        shown = m.get("lessons_shown") or {}
        if shown:
            lines.append("Lessons shown: " + ", ".join(f"{k} {len(v)}" for k, v in shown.items()))
    if m.get("notes"):
        lines += ["", "## Notes", ""] + [f"- {n}" for n in m["notes"]]
    if m.get("errors"):
        lines += ["", "## Errors", ""] + [f"- `{e['span']}`: {e['error']}" for e in m["errors"]]
    if m.get("export_errors"):
        lines += ["", "## Exporter errors (run unaffected)", ""] + [f"- {e}" for e in m["export_errors"]]
    with open(os.path.join(run_dir, "report.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
