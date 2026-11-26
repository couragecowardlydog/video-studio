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
    if m.get("notes"):
        lines += ["", "## Notes", ""] + [f"- {n}" for n in m["notes"]]
    if m.get("errors"):
        lines += ["", "## Errors", ""] + [f"- `{e['span']}`: {e['error']}" for e in m["errors"]]
    if m.get("export_errors"):
        lines += ["", "## Exporter errors (run unaffected)", ""] + [f"- {e}" for e in m["export_errors"]]
    with open(os.path.join(run_dir, "report.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
