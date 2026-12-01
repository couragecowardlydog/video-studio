# The lean production line

Toyota-style standard work for making a video: one pass per step, stop the line on a defect, never build
tools or train agents inside a video. The older `scripted` and `autonomous` modes remain as baselines;
`python -m shorts.studio run --mode lean` runs this line (or set `orchestration: "lean"`).

## Why

Measured from the local usage ledger on Nov 30 (estimates, not invoices). Three researched attempts cost
**$7.33** and none delivered a clean video first time. Where the money went:

| Waste | Evidence |
|---|---|
| Unplanned search | 313 searches, $2.95 (the free Tavily tier is 1,000 credits/month, so cash may differ) |
| Rework loops | 20 writer + 20 critic runs for 3 scripts; the executive producer re-read ~1.2M tokens |
| Building tools inside videos | $1.13 of template building, 5 of 10 builds failed |
| Redoing work after technical failures | 6 narrations, repeated recuts, 2 render failures |
| Cost nobody could see | build spend was billed to `patch-*` ids, not the video that asked for it |

Narration is about $0.03 per minute. It was never the problem.

## The line

| # | Step | Owner | Standard | Stops the line when |
|---|---|---|---|---|
| 1 | Pick the story | showrunner | $0.02 | no suitable topic |
| 2 | Evidence pack | researchers + fact desk | $0.30 | no verifiable facts |
| 3 | Story spine (treatment) | story editor | $0.04 | the editor finds no story to tell (no beats), a beat rests on no fact |
| 4 | Script, verified | writer + critic + cold viewer | $0.15 | a hard script gate fails, or the viewer is still lost after one repair |
| 5 | Script approval | you | - | the script is not approved |
| 6 | Voice direction | sound designer | $0.015 | - |
| 7 | Voice track | narrator | $0.03/min | narration cannot be recorded |
| 8 | Picture edit | director | $0.05 | - |
| 9 | Assemble and render | renderer | $0.03 | the renderer fails |
| 10 | Media QA and thumbnail | qa gates | $0.07 | a blocking media gate fails |

The standards live in `shorts/studio/lean.py` (`STEPS`). They are targets from the ledger, not limits.
Nothing in the line caps a reel's length: the story editor still sets it from the material.

What changes against the old modes (`plugins.DEFAULTS["lean"]["overrides"]`, applied only to lean runs):

- **One pass per step.** The writers' room is one draft and one review (`max_revisions: 0`); the single
  script repair covers a lost cold viewer, a lint failure, an unsupported claim or a blocker note, then the
  line stops. No executive producer, no in-run capability scout or template building, no per-run retrospective.
- **Bounded research.** Five desks, three searches each, no researcher dispatch from the fact desk. A queued
  follow-up happens once, and only while a *required* viewer question is unanswered. Identical questions asked
  by different desks are answered from the run's notebook, and a page read once is cached on disk, so neither is
  paid for twice. Gaps that stay open are written into the run notes, never guessed.
- **Poka-yoke.** Before any spend, preflight checks the API keys for the roles in use, ffmpeg/ffprobe, the
  stock-footage key (a missing music key is a warning: the video ships without a bed), and the story file
  is loaded by the renderer's own loader before the long render starts.
- **Andon.** A step costing more than `andon_ratio` (2x) its standard, and more than `andon_min_usd` ($0.03)
  over it, stops the run as `andon_cost`. Defects stop it by their own status (`rejected_script`, `no_story`,
  `failed_render`, ...). Neither is a hard budget; a good run is never aborted for money alone.

## Approving and resuming

The line stops at `awaiting_approval` before any voice or render money is spent, and writes
`runs/<id>/script.md`: the spoken script beat by beat, the facts behind each beat, what the research could not
find, the critic and cold-viewer results, and the cost so far.

```
python -m shorts.studio run --mode lean --topic "..."
python -m shorts.studio approve <run_id>                      # voice, cut, render, QA
python -m shorts.studio reject <run_id> --note "open with the 40% figure"   # one rewrite, back for approval
python -m shorts.studio resume <run_id>                       # after a failed voice/render
python -m shorts.studio resume <run_id> --continue            # after reviewing a cost andon
python -m shorts.studio lean-report <run_id>                  # standard vs actual per step
```

Finished steps are never redone: the line skips every step whose artifact is on the saved board and not stale.
A resumed run's voice comes back from the run's narration cache (identical request, no new TTS), and the cut
is kept. Set `lean.approve_script: false` for fully automatic runs. Paused runs enter `runs/memory.jsonl`
once, when they finish, with their cumulative cost.

## The lab

Improving the process is separate work with its own budget (`lab.build_budget_usd`, $1.00):

```
python -m shorts.studio lab backlog     # graphics production asked for that no template draws
python -m shorts.studio lab build       # scout -> engineer for the backlog, under the lab budget
python -m shorts.studio lab review      # batch retrospective over runs production did not review
python -m shorts.studio lab history     # every build attempt, with the engineer's own reason
```

A lean video that needs a missing graphic falls back to the nearest template and queues the request in
`evolution/graphic_requests.jsonl`. `lab build` skips a template that already failed
`lab.max_failed_attempts` times unless `--retry`. The engineer now refuses to start while the untouched test
suite is red (`code_evolution.require_green_baseline`); four of the five failed Nov 30 builds were patches
validated against a red baseline. `lab history` backfills those from the run manifests:
`full_suite_failure` x3 (a scout test that was red at the time), `needs_shared_code_change` x2.

## Cost accounting (what changed so the numbers are true)

- Work billed to a nested run (an engineer patch built for a video) rolls up to the video's total and carries
  its `root_run_id` in the ledger. `ledger_rows(run_id, root=True)` selects by the owning run.
- `cost_by_stage` is exclusive and sums to the run total: each span's own cost goes to its nearest `stage.*`
  ancestor, and orchestration or span-less calls are `overhead`. Resumed runs sum every phase.
- Ledger rows carry `requests` (a single agent run makes several model requests), and an agent run that fails
  is still metered (`agent_run_failed`).
- `economics.summary()` adds `first_pass_yield`, a waste split (undelivered runs, rework stages, overhead),
  `by_provider_usd`, `cash_usd` (set `providers.tavily.free_credits_per_month` to value the free tier as free)
  and `model_requests`. Run records carry a `rework` block (script repairs, voice takes, renders, ...).

## What the live check found (run `20261130-185156-8fd3`)

The first live lean run reached the script step for the Black Friday story and cost **$0.43**: pick $0.007,
evidence $0.384 (20 searches, 23 pages read, 13 facts; against a $0.30 standard), spine $0.016, script $0.024. Search
was $0.27 of it and all OpenAI reasoning $0.16, which is why model routing is not the lever; evidence is.
It also exposed three defects, all fixed:

1. The story editor held the story (the fifth Black Friday video) with **0 beats** and the line carried on to
   write a 0-word script. An empty treatment now stops the line as `no_story`.
2. The follow-up research round ($0.067) added nothing. It now runs only for an unanswered required question.
3. A resumed run lost the voice director's per-beat delivery, because the plan's int keys come back from JSON as
   strings, which would have re-recorded the voice with different direction. Fixed in `assembler.voiced`.

The run then stopped on `429 You have no credits remaining` from OpenAI, so **the full three-story replay
(and with it the model-routing comparison) has not been run**. Add credits, then:

```
python -m shorts.studio run --mode lean --topic "<story>"      # three stories, compare with docs/LEAN.md's table
python -m shorts.studio resume 20261130-185156-8fd3            # the interrupted run carries on from its saved board
```

The $0.30-0.45 per video target is still an estimate. The live numbers so far put a first-pass video nearer
$0.45-0.60 until the evidence step comes in on its standard.
