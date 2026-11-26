# Studio: a self-evolving creative crew

`python -m shorts.studio` turns a trending topic into a finished vertical Short using a crew of AI
agents. Each trend type gets its own storytelling, editing and sound playbook. Every run is measured
(quality gates, cost, traces), and the crew improves its own playbooks over time.

```
trend ─► Showrunner ─► Researcher ─► Writers' room ─► Cold viewer ─► Director ─► Sound designer ─► Assembler ─► Renderer
          (archetype,    (cited facts)  writer ⇄ critic   (retell,       (edit plan) (host voice/    (story JSON) (existing
           host, angle)                 ≤2 rounds, producer hook/payoff)               music/sfx)                 pipeline)
                                       breaks deadlocks
                                      one bounded repair
```

## Commands

| Command | What it does |
|---|---|
| `python -m shorts.studio run` | Full run: discover a trend, then deliver a video or reject it with reasons |
| `run --topic "…" --archetype explainer` | Cover a given topic, optionally forcing an archetype |
| `run --no-render` | Stop after the story JSON. No TTS or render spend, useful for testing playbooks cheaply |
| `report <run_id>` | Print the human-readable report for a run |
| `stats` | Unit economics across all runs |
| `metrics <run_id> --views N --avg-view-pct P` | Record audience results, which then drive evolution |
| `evolve [--no-propose] [--code]` | Judge challengers, propose new ones, write code-fix proposals; `--code` also has the engineer draft patches |
| `fix <proposal.md>` | Engineer agent: proposal → bounded patch + new regression test, proven red → green in a sandbox |
| `patch list \| show <id> \| apply <id> \| reject <id>` | Review engineer patches; `apply` re-runs the suite and rolls back on failure |
| `playbooks` | Champion and challenger version for each archetype |

## Archetypes (playbooks)

`shorts/studio/playbooks/*.json` ship 7 seeds: `breaking_news`, `alert_panic`, `awe_wonder`,
`entertainment`, `sport`, `explainer`, `human_interest`. Each playbook covers:

- **story**: framework, structure, hook patterns, tone, values, rules, things to avoid, runtime window
  (`duration_s`) and speaking rate (`wpm`)
- **edit**: rhythm, average shot length, shots per beat, preferred beat kinds, montage, captions, graphics
- **sound**: voice persona and direction, music query and gain, drop at the turn, pauses (0.2–1.0 s), SFX palette
- **rubric_weights**: how the critic's scores are weighted for this archetype. For example, factuality
  dominates in `alert_panic` and emotional arc dominates in `awe_wonder`.

The LLM agents propose. Deterministic code then validates everything against the renderer
contract before anything is rendered:

- `director.apply` drops cut cues that are not spoken in order and charts without real data.
- `sound.clamp` enforces gain, pause and keyword-query limits, and keeps per-line stress words only
  when they are actually spoken in that line.
- `assembler.validate` runs the renderer's own story loader.

## Story length (no fixed cap)

The story decides its length; the publishing platforms set the ceiling (`shorts/studio/length.py`).

1. Each playbook suggests a runtime window (`story.duration_s`, e.g. sport 30–90 s, explainer 40–120 s)
   and a speaking rate (`story.wpm`). Both are evolvable.
2. The showrunner picks `target_duration_s` for the specific story ("a single sharp fact lands in
   25–40 s; a layered explainer may need 60–120 s").
3. The target is clamped to the playbook window and to the shortest `max_s` across
   `target_platforms`, minus `duration_headroom_s` (6 s) for the intro/outro tail.
4. The writer, the critic's lint and the script gates use the word budget derived from that target
   (seconds × wpm ± 15%). The `media.duration` gate checks the platform ceiling.

Platform limits (`platforms` in `studio.json`):

| Platform | Max | Notes |
|---|---|---|
| YouTube Shorts | 180 s | |
| Instagram Reels | 180 s | Longer uploads are allowed (the API accepts up to 15 min), but Reels over 3 min aren't recommended to non-followers |
| Facebook Reels | 90 s | The Reels publishing API accepts 3–90 s; manual uploads have no cap |
| TikTok | 600 s | Not targeted by default |

The default targets are YouTube, Instagram and Facebook, so the ceiling is 90 s. Drop
`facebook_reels` from `target_platforms` to allow stories up to 3 minutes. The music bed is fetched
at least as long as the narration plus an 8 s tail; when the library has no such track, a shorter
one is looped.

## Voice: performed, not read

The `speech` role defaults to **`gpt-realtime-2.1-mini`**, a speech-to-speech conversational model.
It performs the script like a voice actor instead of reading it. `gpt-4o-mini-tts`, `tts-1` and
`tts-1-hd` are deprecated and shut down on **2027-01-06**.

Direction is dynamic per video and per line:

- The sound designer (voice director) writes a structured brief: `character`, `affect`, `tone`,
  `pacing`, `emotional_arc`, `emphasis`, `breath_and_pauses`. It also writes a `delivery` for every
  beat: `emotion`, `pace` (`slow`, `measured`, `conversational` or `brisk`), up to two `stress`
  words, and an acting `note`.
- The assembler writes `beats[].delivery` into the story JSON. Hand-written stories can use it too.
- `narration.performance()` composes a vendor-neutral prompt from the role, the delivery rules, the
  voice direction and line-by-line direction. Any `speech` provider receives it as `instructions`.
- The writer writes for the ear: contractions, short clauses, and punctuation used as breath.

The OpenAI adapter routes by model family:

- `gpt-realtime*` uses the Realtime WebSocket.
- `gpt-audio*` uses Chat Completions audio.
- Anything else uses `/audio/speech`.

Conversational models can paraphrase or add a preamble. The adapter therefore adds a "narration
engine" guard, compares the model's transcript with the script (missing and added words both count),
and retakes once below 90%. Local alignment (`media.narration_alignment` ≥ 85%) still applies.

| Speech model | Measured cost | Notes |
|---|---|---|
| `gpt-realtime-2.1-mini` (default) | ~$0.025 per narrated minute | ~20 audio tokens/s at $20 per 1M |
| `gpt-audio-1.5` | ~$0.08 per minute | Not deprecated; set `roles.speech.model` |
| `gpt-4o-mini-tts` | ~$0.015 per minute | Deprecated; flatter delivery |

The `voices.openai` personas map to Realtime voices: `cedar`, `marin`, `ballad`, `verse` and `coral`.
`nova` is not available on Realtime.

## Writers' room (bounded negotiation)

`shorts/studio/negotiation.py`. The writer and the critic negotiate instead of the critic dictating
rewrites. The protocol, not the agents, decides how long they talk:

1. **Draft:** the writer drafts from the brief.
2. **Review:** the critic scores against the rubric. It gives at most 3 prioritised notes, each with
   an id, a severity (`blocker` only for factual, legal or comprehension failures) and an exact fix,
   plus the single change that would make it ship.
3. **Respond:** the writer answers every note. It either accepts the note and fixes the script
   surgically, or pushes back with a reason (for example, the fix needs a fact that isn't in the
   supplied research, or would drop an attribution). It may sharpen the angle using only facts from
   supplied research and headlines. It always revises the best draft so far.
4. **Rule:** the critic sees its previous review and the responses. It concedes or holds each
   push-back, then re-scores starting from its previous scores, so scores move because the draft
   changed rather than because of sampling noise.
5. Steps 3–4 repeat at most `max_revisions` (2) times. They stop early on **consensus**, or on
   **stalemate**: a round that gains less than `min_revision_gain` (0.2) ends the talk, unless it
   fixed a hard failure; a round that introduces one also ends it. A clean draft always outranks a
   higher-scoring draft with a hard failure.
6. **Arbitrate (once, only for clean near misses):** if there is no consensus but the best draft is
   within `arbitration_band` (0.75) of the bar, the producer makes one ship/kill call on audience
   impact. A near miss counts as clean when it has no lint problems, no unsupported claims, no blocker
   notes and factuality ≥ 7. It cannot ask for another rewrite.

The worst case is 2 + 2 × `max_revisions` + 1 = 7 agent turns. Hard failures (lint, unsupported
claims, blocker notes, moderation) can never be overruled. The full exchange (push-backs, rulings, angle, gain per
round, producer ruling) is stored in `run.json` under `negotiation` and shown in `report.md`.

**Why not free-form Agents SDK handoffs?** The OpenAI Agents SDK supports two multi-agent patterns:

- **Handoffs:** a specialist takes over the conversation.
- **Agents as tools:** a manager calls specialists as bounded helpers.

`max_turns` caps a run, but neither pattern is a negotiation. Two agents handing off to each other
would end only at `max_turns`, with no notion of progress, consensus or cost. So the protocol lives in
code as a small state machine. Each turn is still an agent run through the `AgentRuntime` port, which
is the Agents SDK by default: turns show up in OpenAI Traces, and the protocol keeps working on any
other runtime.

**Why the old loop kept rejecting.** In five live runs, scores oscillated between rewrites (for
example 6.92 → 6.52). The critic re-scored every draft from scratch, the writer rewrote everything to
satisfy five or more notes, and novelty stayed at 5 because the brief's angle was a headline summary
the writer couldn't change. Meanwhile the critic prompt said "most drafts are 5–6" with a 7.0 bar.
The critic now scores against explicit anchors (5 = headline summary, 7 = publishable), the
showrunner must find an angle the headline itself doesn't give, and the writer may sharpen it.

## Models: right model for the job, at the right price

Each crew member uses an `ai.json` role, so the model behind it is a config change. These are the
defaults, measured on live runs in November 2026 (prices per 1M input/output tokens):

| Role | Model | Used by | Why |
|---|---|---|---|
| `editorial` | `gpt-6.2-sol` medium ($2/$10) | showrunner, producer | One high-leverage call each: topic, angle, ship/kill. ~$0.015 per run. |
| `creative` | `gpt-6.1-terra` medium ($1/$5) | writer | Bake-off below: same quality as Sol/Astra at 1/2–1/5 the cost. |
| `judge` | `gpt-6.2-sol` low ($2/$10) | critic, evolver | A different model from the writer (limits self-preference). Agreed with an Astra judge within ~0.3 at 1/4 the cost. |
| `craft` | `gpt-6.1-terra` low ($1/$5) | director, sound designer | Rule-heavy structured plans that need taste (voice direction, shot choice). Terra is also the visual-reasoning tier, for a future frame-level visual QA. |
| `code` | `gpt-6.2-sol` medium | engineer | OpenAI's recommended tier for bug fixes in an existing codebase. |
| `vision` | `gpt-6-luna` low, detail high ($0.10/$0.50) | footage judge | Scores stock-clip preview frames per shot, ~$0.0005 a shot. In a 12-shot test it re-scored itself within ±0.8 and picked the same top clip as Terra at 1/7 the price. |
| `fast`, `search` | `gpt-6-luna` low ($0.10/$0.50) | utilities, scout web search | Small, repeatable jobs; web search verified. |
| `smart` | `gpt-6.2-sol` medium | legacy `python -m shorts --auto` | Replaces `gpt-5`. |
| `speech` | `gpt-realtime-2.1-mini` | narration | See "Voice" above. |
| `image` | `gpt-image-2.6-flare` medium | thumbnail | ~$0.035 per thumbnail. |
| `cold_viewer` | `gpt-6-luna` low | comprehension QA | Reads only the spoken script and must retell it before any render spend. |
| `embed`, `moderation` | `text-embedding-3-small`, `omni-moderation-latest` | memory, script gate | Cheapest that work; moderation is free. |

`gpt-5` and `gpt-5-mini` shut down on 2026-12-11; nothing uses them any more.

**Writer bake-off** (two briefs from rejected runs; each draft scored by both a Sol and an Astra critic):

| Writer | Cost per draft | Latency | Score (Sol / Astra judge) |
|---|---|---|---|
| `gpt-6.1-terra` medium | $0.0095 | ~27 s | 5.96–6.00 / 5.96 |
| `gpt-6.2-sol` medium | $0.016 | ~22 s | 5.88–6.16 / 5.88–6.17 |
| `gpt-6.2-astra` low | $0.048 | ~14 s | 5.80–6.33 / 6.04–6.88 |

No writer model fixed the scores: novelty stayed at about 5 for all of them. The bottleneck was the
angle and the review process, which is why the writers' room exists. Astra is the fastest and its
best draft scored highest, but at 5× Terra's cost it isn't worth it by default. To try it, set
`roles.creative.model` to `gpt-6.2-astra` with `"reasoning": "low"`. For non-urgent evolver or batch
work, OpenAI's background requests are 30–40% cheaper.

## Quality gates (nothing broken ships)

`shorts/studio/qa.py`. Any failing *block* gate stops delivery.

| Stage | Gate | Default |
|---|---|---|
| Script (before any TTS spend) | lint (hook first, end last, one turn, cues spoken, numbers as words) | 0 problems |
| | words (writer budget enforced by lint; this gate is the publishable range) | derived from platform window |
| | critic weighted score | ≥ 7.0, or ≥ 6.25 if the producer ruled "ship" on a clean near miss |
| | unsupported claims | 0 |
| | cold viewer (script-only retell, clear opening, ending payoff) | all required |
| | critic blocker notes (factual, legal, comprehension) | 0 |
| | moderation (`omni-moderation-latest`, free) | not flagged |
| Media (measured with ffprobe/ffmpeg) | has audio / has video | required |
| | mean loudness | ≥ −40 dB |
| | silent share | ≤ 35% |
| | duration | 15 s – platform ceiling (90 s by default) |
| | resolution | 1080×1920 |
| | black frames | ≤ 5% |
| | narration alignment (script words heard in audio) | ≥ 85% |
| Footage (warn only) | `footage.relevance`: lowest footage-judge fit of any shot | ≥ 5 / 10 |

Videos that fail QA are renamed `rejected.mp4` inside their run folder and get no thumbnail. The base renderer also
no longer ships silent videos: if narration fails, `python -m shorts` now aborts unless you pass
`--allow-silent`.

## Footage: judged before download

Picking stock clips by title words picked lemons for "headphones on bright table" and cups for
headphones, because Pexels titles are loose and its `tags` field is always empty. Now
(`shorts/footage.py`, `shorts/footage_judge.py`, `shorts/providers/pexels.py`):

1. **Search wide, cheaply.** One Pexels v1 request per query (`per_page=30`, `size=medium`, both
   orientations), cached for 7 days. Pexels allows 200 requests an hour.
2. **Look before downloading.** Each shot's candidates (up to 24) are drawn as one numbered grid of 3
   preview frames each and scored 0–10 by the `vision` role against the story title, the beat's line and
   the query. All shots are judged in parallel, and judgments are cached in `build/analysis/judge/`.
3. **Download only the best 3** per shot. Selection then ranks fit above window quality: fit < 4 is a last
   resort. Each shot's `fit`, `why` and `judged` (`vision` or `title`) are written to `timeline.json`.
4. **Never block, always learn.** Off-topic picks (fit < 5) raise the warn-only `footage.relevance` gate.
   They are listed in `report.md` and saved as `footage_misses` in `runs/memory.jsonl`. The director's
   prompt then shows the recent misses ("do not repeat them"), and the evolver sees them as playbook
   evidence and as code proposals.
5. **Fallback.** If there is no vision provider, the budget is spent or a call fails, ranking falls back
   to title words; a render never fails because of the judge.

The director also writes 2–4 word, subject-first queries now, and never films a metaphor literally.
In a test on 12 real shots, the pick's average fit was 3.7/10 with title matching and 8.2/10 with
short queries plus the judge. A live re-render of the Black Friday story judged 15 shots for $0.007
(mean fit 7.9, lowest 6).

## Hosts and story quality

The studio brand defaults to **Signal & Story**. A stable fictional correspondent is assigned by
story archetype: Maya Chen (news/explainers), Leo Brooks (sport), Nina Reyes (culture/entertainment),
and Amara Okafor (people/wonder). Each maps to a configured speech-provider voice persona, so voice
IDs can be changed without changing the host. A small name/role card appears after the cold open; it
does not interrupt the first line with a generic introduction. The host gives the script a consistent
point of view, but is a fictional studio presenter, not a real journalist or witness; it may not
claim to have witnessed events or invent personal experiences.

The story is no longer written from headlines alone. After the showrunner chooses an angle, a bounded
research step uses the configured web-search role to gather cited context. The writer and critic see
the answer and its source URLs; those links are included in the published description. If research
returns no citations, the run stops before script generation.

After the writer/critic room, a separate cold-viewer agent sees only the spoken lines. It must return a
plain-language retelling, identify the opening promise and its ending payoff, and report no confusion.
If it finds a gap (or script lint fails), the writer gets one bounded repair turn and the script is
checked again; otherwise `script.cold_viewer` blocks before TTS/render spend. The writer must open with
the event and stakes, explain context, give evidence, land a supported turn, then close with a takeaway
and a specific question—no generic “comment below”.

This is a testable starting point, not a promise of reach. YouTube recommends reading the Shorts
“viewed vs. swiped away” and audience-retention reports; compare host/archetype performance using those
native analytics, average view duration, shares and meaningful comments. Keep the brand consistent,
then use measured performance—not assumptions about names or personas—to evolve the lineup.

Research basis:
- [YouTube: Five tips to master Shorts](https://blog.youtube/creator-and-artist-stories/five-tips-to-master-shorts/) emphasizes authentic perspective and listening to audience signals; it cautions against an obviously performed persona.
- [YouTube Shorts analytics](https://support.google.com/youtube/answer/12942217) surfaces viewed-versus-swiped-away and other Shorts metrics; [audience retention](https://support.google.com/youtube/answer/9314415) shows where viewers start and stop watching.
- [Meta: Rewarding original creators on Facebook](https://about.fb.com/news/2026/03/rewarding-original-creators-on-facebook/) says Reels that merely narrate existing content without meaningful analysis may be deprioritized. A source-backed host needs to add explanation, not just read headlines over stock video.
- [Meta: AI-generated content labels](https://about.fb.com/news/2024/04/metas-approach-to-labeling-ai-generated-content-and-manipulated-media/) says Meta may label AI-generated video/audio when it detects shared signals or a creator discloses it. [YouTube's disclosure guidance](https://support.google.com/youtube/answer/14328491) requires disclosure for realistic AI-generated or meaningfully altered content. Check each platform's current upload flow; fictional host names are not evidence of a real human presenter.

## Observability

Each run writes everything to one folder, `runs/<run_id>/`:

- `video.mp4` (or `rejected.mp4`), `preview.mp4`, `contact.jpg`, `credits.txt`, `thumbnail.png`
- `story.json`: the assembled story the renderer consumed
- `build/`: render intermediates (narration take, shots, timeline, `alignment.json`)
- `trace.jsonl`: one span per stage and agent call, with duration, cost, tokens, attributes, errors and tracebacks
- `run.json`: the full manifest (brief, every draft score, final script, edit and sound plans, gates, media report, cost by stage)
- `report.md`: a readable summary

The same spans are exported to the **OpenAI Traces dashboard** (platform.openai.com/traces),
grouped by run id, through `OpenAITraceExporter`. Exporters are plugins, and a failing exporter is
recorded in `export_errors` but never breaks a run. Set `"trace_exporters": []` to stay local only,
or register your own (Langfuse, OTel, …) with `plugins.register_exporter`.

TTS runs inside the renderer subprocess. The run id and span are passed down through the
`STUDIO_RUN_ID` / `STUDIO_SPAN` env vars, so subprocess costs are attributed to the `render` stage.

## Unit economics

Every AI call is metered in `build/ai_usage.jsonl` (tagged with `run_id` and `span`) and rolled up
per span. Guards, cheapest first:

1. Weak topics stop after the showrunner (about $0.003).
2. Weak scripts stop before TTS or rendering.
3. A projected render-plus-thumbnail cost is checked against `run_budget_usd` before any audio is generated.
4. The registry's `daily_budget_usd` (in `ai.json`) caps the whole day.

`stats` reports cost per delivered video, cost per video minute, waste (spend on undelivered runs),
cost by stage and archetype, the most frequent gate failures, and cost per 1k views once you record
metrics.

Observed in live runs, November 2026:

| Stage | Cost |
|---|---|
| Showrunner (Sol) | ~$0.015 |
| Writers' room (1–3 drafts, 1–3 reviews, ≤1 producer ruling) | ~$0.02–0.08 |
| Director + sound (Terra) | ~$0.01 |
| TTS (`gpt-realtime-2.1-mini`) | ~$0.025 per narrated minute |
| Thumbnail (medium quality) | ~$0.035 |
| **Delivered video total** | **~$0.06–0.13** (consensus on draft 1 ≈ $0.06; two revision rounds ≈ $0.13) |

## Self-evolution

`python -m shorts.studio evolve` runs three loops:

1. **Selection.** Champion vs challenger per archetype. With `explore_rate` probability a run uses the
   challenger. Fitness is audience retention when recorded (`avg_view_pct`), otherwise the critic
   score; QA failures score 0. After ≥3 challenger runs, the challenger is promoted if it beats the
   champion by 0.3, and retired if it is 0.3 worse or after 10 runs without a clear result.
2. **Variation.** The evolver agent reads recent evidence (weak rubric criteria, critic issues, gate
   failures) and proposes 1–4 playbook changes with a hypothesis. Changes are limited to
   `playbook.MUTABLE` and must pass `playbook.validate`. Anything else is refused and logged.
3. **Repair.** Recurring gate failures and span errors are clustered into
   `evolution/proposals/*.md`, with evidence and a hypothesis. The engineer agent then turns them
   into code (below). Proposals the playbook evolver owns (`script.critic_score`) are skipped.

Every decision is appended to `evolution/journal.jsonl`.

### Code evolution (engineer agent)

`python -m shorts.studio fix evolution/proposals/<name>.md` (or `evolve --code` for all code-owned
proposals without a validated patch) runs `shorts/studio/engineer.py`:

1. **Investigate.** The engineer gets the proposal, an index of editable files and the files the
   proposal names. It may ask to read more files (up to 4 per turn) before writing a patch, or
   decline when the problem is not a code bug.
2. **Patch, test first.** A patch is exact find/replace edits plus one new
   `tests/test_evolved_<name>.py` regression test.
3. **Boundaries** (`code_evolution` in `studio.json`) are enforced in code, not in the prompt:
   - edits only under `allowed_paths` (default `shorts/`, `storyteller.py`), Python files only
   - `protected_paths` can never be edited: `qa.py` (delivery gates), `plugins.py` (gate thresholds),
     `engineer.py` (these rules), `ai.json`, `studio.json`, `.env`
   - existing tests are read-only, and tests can only be added, so the suite can only grow
   - limits: `max_files` 6, `max_changed_lines` 250, `max_turns` 4, `max_cost_usd` $0.50 per proposal
4. **Validate in a sandbox.** The code is copied to a temp directory with API keys removed from the
   environment. The new test must **fail** on current code (red), then the new test and the
   **full existing suite** must pass with the fix (green). Failures are fed back to the engineer for
   another attempt, up to `max_turns`.
5. **Review.** Results go to `evolution/patches/<id>/`: `README.md` (summary, root cause, risk, cost,
   attempts, diff), `patch.diff`, `patch.json`, `trace.jsonl`. Your working tree is not touched.
6. **Apply on request.** `patch apply <id>` only accepts `validated` patches. It refuses if any target
   file changed since validation, re-runs the full suite in place, and restores the original files
   if it fails (`rolled_back`).

The test runner is configurable (`code_evolution.test_command`, e.g. pytest), and the engineer runs
on the `code` AI role (`ai.json`), so neither is tied to a vendor.

## Swapping vendors

The studio code depends only on ports (`shorts/studio/ports.py`) and on the `shorts.ai` role registry.

| Concern | Port | Default adapter | Swap by |
|---|---|---|---|
| LLM, TTS, image, moderation, search | `shorts.ai` roles | OpenAI | `ai.json` role → provider/model, or `AI_ROLE_<ROLE>=provider:model` |
| Agent execution | `AgentRuntime` | `openai_agents` (falls back to `registry`) | `studio.json` `adapters.runtime` |
| Trend discovery | `TrendSource` | `google_trends` | `adapters.trends` |
| Rendering | `Renderer` | `shorts_pipeline` (subprocess) | `adapters.renderer` |
| Media inspection | `MediaProbe` | `ffmpeg` | `adapters.probe` |
| Audience metrics | `MetricsStore` | `jsonl` | `adapters.metrics` (for example a YouTube Analytics adapter) |
| Trace export | exporter hooks | `openai` | `trace_exporters` |
| Voices | personas → voice ids | `voices.openai` | add `voices.<provider>` |
| Voice direction | `beats[].delivery` + `narration.performance()` | plain-text instructions | any provider that accepts instructions |

To add a vendor, subclass the port, call `plugins.register("<port>", "<name>", Cls)`, and set the name
in `studio.json` (see `studio.example.json`). `tests/test_studio.py` runs the whole crew on fake
adapters in exactly this way.

## Configuration

`studio.json` (or `$STUDIO_CONFIG`) overrides the defaults in `shorts/studio/plugins.py`:

- `crew_roles` (which `ai.json` role powers each agent)
- `run_budget_usd`, `min_critic_score`
- writers' room: `max_revisions`, `min_revision_gain`, `arbitration_band`
- `gates`, `explore_rate`, `thumbnail`
- `platforms`, `target_platforms`, `duration_headroom_s` (runtime ceiling)
- paths: `runs_dir` (default `runs`), `memory` (`runs/memory.jsonl`), `evolution_dir`
- `code_evolution`: engineer boundaries, sandbox contents, test command and limits (defaults in
  `shorts/studio/engineer.py`)
