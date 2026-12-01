"""The offline evaluation set: frozen story cases that judge a craft challenger BEFORE it reaches real runs.

Every run that got as far as a dossier and a treatment is frozen into a case (`freeze`): the brief,
headlines, playbook, host, research and treatment. `run_eval(key, version)` replays the stage that
agent works in on every case twice - once with the champion craft, once with the challenger, every
other agent pinned to its champion and lessons off so only the craft differs - and scores each script
with the same judges production uses: the critic and the cold viewer.

  case score = 0.5 x critic/10 + 0.3 x (cold viewer understood) + 0.2 x (cold viewer would follow)

`verdict(key, version)` reads the saved result: a challenger whose mean score falls more than
`eval.max_regression` x 0.1 below the champion's is a regression and is retired before production.
Only agents whose output the judges can score are evaluable (EVALUABLE); judging the critic with the
critic would be circular. Files: <evolution_dir>/eval/cases/<run_id>.json, eval/results/<key>-v<N>.json.
"""
import datetime
import glob
import json
import os
import statistics

from .. import telemetry
from . import craft, plugins, qa
from .newsroom.board import Board

EVALUABLE = {"story_editor": "treatment", "writer": "write", "producer": "write"}
CASE_KINDS = ("brief", "headlines", "playbook", "research", "treatment")


def settings():
    return plugins.config()["eval"]


def _dir(*parts):
    return os.path.join(plugins.path(plugins.config()["evolution_dir"]), "eval", *parts)


def evaluable(key):
    return key.split("@")[0] in EVALUABLE


def freeze(m, board):
    """Save this run's story inputs as an eval case. Returns the path, or None if the run got too little."""
    if not (board.get("dossier") and board.get("treatment") and m.get("host")):
        return None
    case = {"run_id": m["run_id"], "frozen": datetime.datetime.now().isoformat(timespec="seconds"),
            "archetype": board.get("brief")["archetype"], "topic": board.get("brief")["topic"],
            "host": m["host"], "target_duration_s": m.get("target_duration_s"),
            **{k: board.get(k) for k in CASE_KINDS}}
    os.makedirs(_dir("cases"), exist_ok=True)
    path = _dir("cases", f"{m['run_id']}.json")
    with open(path, "w") as f:
        json.dump(case, f, default=str)
    for old in sorted(glob.glob(_dir("cases", "*.json")))[:-settings()["max_cases"]]:
        os.remove(old)
    return path


def cases(archetype=None, limit=None):
    out = [plugins.read_json(p) for p in sorted(glob.glob(_dir("cases", "*.json")), reverse=True)]
    out = [c for c in out if not archetype or c["archetype"] == archetype]
    return out[:limit] if limit else out


def score(review, cold):
    return round(0.5 * (review.get("weighted") or 0) / 10 + 0.3 * bool(qa.cold_viewer_passes(cold))
                 + 0.2 * bool(cold.get("worth_following")), 4)


def replay(tracer, case, key, version, log=lambda *_: None):
    """Re-run the stages `key` works in on one case with `key` pinned to `version`. Returns the scores."""
    from .newsroom.stages import Newsroom
    from .team.cold_viewer import check as cold_check
    pinned = {k: v["champion"] for k, v in craft.status().items()}
    pinned[key] = version
    ctx = craft.begin(forced=pinned, lessons=False)
    ctx.story(case["archetype"], case["topic"])
    board = Board()
    for kind in CASE_KINDS[:-1]:
        board.put(kind, case[kind])
    board.put("dossier", {"dossier": case["research"]["dossier"], "sources": case["research"]["sources"]})
    m = {"run_id": f"eval-{case['run_id']}", "notes": [], "gates": [], "host": case["host"],
         "target_duration_s": case["target_duration_s"]}
    room = Newsroom(tracer, m, case["topic"], case["archetype"], render=False, board=board, log=log)
    if EVALUABLE[key.split("@")[0]] == "treatment":
        room.treatment()
    else:
        board.put("treatment", case["treatment"])
    room.write()
    draft, review = board.get("script")["draft"], board.get("script")["review"]
    cold = cold_check(tracer, draft, room.pb, room.dossier_view())
    return {"case": case["run_id"], "critic": review["weighted"], "understood": bool(qa.cold_viewer_passes(cold)),
            "worth_following": bool(cold.get("worth_following")), "score": score(review, cold),
            "title": draft["title"]}


def run_eval(key, version=None, limit=None, log=print, replay_fn=replay):
    """Champion vs `version` (default: the current challenger) on the frozen cases. Saves and returns the result."""
    if not evaluable(key):
        raise ValueError(f"{key} is not evaluable offline (evaluable: {', '.join(EVALUABLE)})")
    st = craft.status().get(key) or {"champion": 1, "challenger": None}
    version = version or st.get("challenger")
    if not version:
        raise ValueError(f"{key} has no challenger to evaluate")
    archetype = key.split("@")[1] if "@" in key else None
    picked = cases(archetype, limit or settings()["max_cases"])
    if not picked:
        raise ValueError("no frozen eval cases yet (they are saved automatically from runs)")
    rid = f"eval-{key.replace('@', '_')}-v{version}-{datetime.datetime.now():%Y%m%d-%H%M%S}"
    exporters, _ = plugins.exporters()
    rows, cost = [], 0.0
    for case in picked:
        row = {"case": case["run_id"], "topic": case["topic"]}
        for arm, v in (("champion", st["champion"]), ("challenger", version)):
            with telemetry.Tracer(_dir("traces", rid, f"{case['run_id']}-{arm}"), f"{rid}-{arm}", exporters,
                                  metadata={"kind": "eval", "key": key, "arm": arm}) as tracer:
                try:
                    row[arm] = replay_fn(tracer, case, key, v)
                except Exception as e:
                    row[arm] = {"score": 0.0, "error": f"{type(e).__name__}: {str(e)[:200]}"}
                cost += tracer.cost_usd
        log(f"  {case['topic'][:50]}: champion {row['champion']['score']:.2f} vs challenger "
            f"{row['challenger']['score']:.2f}")
        rows.append(row)
    cost = round(cost, 4)
    a = [r["champion"]["score"] for r in rows]
    b = [r["challenger"]["score"] for r in rows]
    result = {"key": key, "champion": st["champion"], "challenger": version, "cases": len(rows),
              "mean_champion": round(statistics.mean(a), 4), "mean_challenger": round(statistics.mean(b), 4),
              "cost_usd": cost, "at": datetime.datetime.now().isoformat(timespec="seconds"), "rows": rows}
    result["regression"] = result["mean_challenger"] < result["mean_champion"] - settings()["max_regression"] * 0.1
    os.makedirs(_dir("results"), exist_ok=True)
    with open(_dir("results", f"{key}-v{version}.json"), "w") as f:
        json.dump(result, f, indent=1)
    return result


def verdict(key, version):
    """The saved eval result for this challenger: {mean_champion, mean_challenger, regression, cases} or None."""
    path = _dir("results", f"{key}-v{version}.json")
    if not os.path.exists(path):
        return None
    r = plugins.read_json(path)
    return {k: r[k] for k in ("mean_champion", "mean_challenger", "regression", "cases")}
