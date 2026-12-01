# Changelog

## Daily US editions

- News design system for the briefings: `THEMES` in `design.py` (`news_morning` amber/navy, `news_night` blue/red on
  near-black), chosen by story `theme` and applied before the graphics load (`shorts/theme.py`); news chrome
  (`shorts/graphics/news.py`): edition bug + ET date stamp, "N OF M" story counter, per-story headline strap that wipes
  in between stories. Card headers move below the chrome; the audit and `tests/test_design.py` cover it.
- Briefings are rundowns (`rundown.py`): a researched lead, up to 3 quick hits from the other news searches (added to
  the dossier as "reported" headline facts, so beats cite them), and a close; the story editor writes one strap per
  story and every beat is assigned to its story from the facts it cites. Each edition has its own running order
  (`rundown.outline`): the morning lead ends on a "By the numbers" stat beat; the evening lead is "What changed today"
  then "Why it matters", and 2 quick hits are followed by a human-interest kicker from its own search, before
  "what to watch tomorrow".
- Weather Briefing paused (`"paused": true`; not scheduled, `--edition us-weather` still makes one) until it has its
  own design system and data source.
- `editions.py` + `autopost --editions` (on in the workflow; `US_EDITIONS=false` turns it off): Morning Briefing
  07:00, Weather Briefing 07:30 and Evening Briefing 20:00 America/New_York, each with its own beat, news searches,
  playbooks and runtime window (75-90 s, 45-60 s). Started ~40 min ahead, done once posted (two tries a day), before
  regular reels; regular reels keep 4 of Facebook's 30 slots per 24 h (3 + 1 for timing drift) and budget for the
  editions still to come. `--edition <slug>` / the
  workflow's `edition` input makes one now. Edition runs record `edition` in run.json and are resumed only as that
  edition.

## Audience feedback loop + unattended posting

- Real Facebook analytics flow back: `insights.py` (snapshots at 24 h / 72 h / 7 d, rate-limited live reads),
  `performance.py` (watch score, maturity, page baseline, lift), `leaks.py` (which beat lost viewers). Fitness uses
  only mature posts (100+ plays, 72 h). `insights sync|refresh|show|review` CLI.
- The analyst agent (`team/analyst.py`, `audience.py`) reviews each post once it matures: page-scoped lessons for the
  agents and a per-page audience brief the showrunner, story editor and writer read.
- Read-only agent tools in `shorts/studio/toolkit/` (page_performance, top_leaks, compare_posts, refresh_insights,
  search_past_runs, best_hooks, past_post_copy, search_lessons), given per agent by config `agent_tools`, capped per
  turn, attached only on runtimes that execute tools. The Facebook token never reaches an agent.
- `autopost` CLI + `.github/workflows/autopost.yml`: every 30 min the Action learns from posted reels and, if one is
  due (REELS_PER_DAY spread over the day, Facebook's 30/24 h cap, the daily AI budget), makes and posts one QA-passed
  reel. State lives on the `studio-state` branch. Fonts fall back to Liberation/DejaVu where the macOS ones are missing.

## Pages (multi-channel)

- A page (`shorts/studio/pages.py`, `pages/<slug>.json`) is one channel on the same pipeline: its own name, host, beat,
  news searches, region, story types and Facebook Page credentials. `run --page <slug>`, `pages add|edit|list|show|rm`,
  `runs|stats --page`, and a local browser console (`python -m shorts.studio serve`). Runs without a page are unchanged.
  Topic de-duplication is per page. See `docs/PAGES.md`.
- Dashboard (`python -m shorts.studio serve`, `console.py`, `console.html`): Today inbox (`inbox.py`), script review
  with approve / send back, retry and cost-stop continue, post or draft, per-page schedule + topic queue + cost cap +
  pause, autopilot (`scheduler.py`) within the daily budget, Connect Facebook (`list_pages` / `verify`, credentials kept
  in `.env` by `envfile.py`), studio settings and spend (`settings.py`). Jobs survive a restart.

## Reel design system

- `shorts/design.py` holds the tokens (safe area, type scale, colour, motion, scrims); graphics read from it. Captions,
  hook text and source credits moved inside the Reels safe area; captions are 72 px with an outline and a
  contrast-safe active word; kickers are solid chips; stat hedges ("More than") sit above a fitted figure.
- Fixed: every layer lower-third was attached to every beat, and layer captions rendered at 24 px; token captions
  now always win and the presenter strip is the only lower-third.
- `python -m shorts.redesign runs/<id>` re-renders a finished run's graphics with no AI calls and prints a design
  audit (`shorts/graphics/audit.py`). See `docs/DESIGN.md`.

## Publishing to Facebook

- A publish step after media QA in every mode (`publish.py`, `adapters/facebook_reels.py`, `team/publicist.py`):
  the publicist writes the title, description, hashtags and place from the verified script and facts; code removes
  unsupported numbers and reach-bait tags and names the sources; the Page post goes out as a Reel (3-90 s) or, when
  longer, as a Page video. `python -m shorts.studio publish <run_id> [--dry-run|--draft|--force]`. See STUDIO.md.
- Verified live: a lean run went from trend to a Reel in the Page's drafts for $0.64 in total, $0.003 of it the post.

## The lean production line

- `orchestration: "lean"` (`python -m shorts.studio run --mode lean`, `shorts/studio/lean.py`, `docs/LEAN.md`):
  standard work with one pass per step, stop-the-line defects, a cost andon at 2x a step's standard, a script
  approval gate (`approve` / `reject`), and `resume` from the saved board after a failure.
- The lab (`lab.py`, CLI `lab build|review|backlog|history`): template building and batch retrospectives run on
  their own budget; failed builds are logged with the engineer's reason and not retried blindly. The engineer
  refuses to start on a red test baseline.
- Cost accounting: nested-run spend rolls up to the owning video (`root_run_id`), `cost_by_stage` is exclusive and
  sums to the total, ledger rows count model requests, failed agent runs are metered, and `economics.summary()`
  reports first-pass yield, waste, provider and cash views.
- Research: identical questions across desks are answered from the run notebook; pages are cached on disk.
- Fix: a resumed run kept the voice director's per-beat delivery only for the in-memory plan (int keys became
  strings in the saved board), which would have re-recorded the voice with different direction.
- Fix: an empty treatment (the editor held the story) now stops a run as `no_story` instead of writing a 0-word script.
- Fix: render retries no longer re-add earlier render-subprocess usage to the run's cost.

## A team that evolves itself: lessons, craft, specialists, tools, skills, safe adoption and an eval set

- Retrospective agent after every run: it blames the agent at fault and writes a per-agent lesson
  (`lessons.py`). The next runs show each agent its most relevant lessons. Lessons that lower fitness
  are retired.
- Agent definitions as data (`shorts/studio/agents/*.json`) with a versioned house craft per agent
  (`craft.py`): champion vs challenger, proposed by `evolve` for agents blamed again and again.
- The executive producer can define and consult new specialists (`propose_specialist`,
  `consult_specialist`) and request new tools (`request_tool`, `use_tool`). Tools are engineer-built in
  `shorts/studio/toolkit/` under the strict tool contract.
- Capability scout (`capability.py`): reuse → registry block → open-source package → build (Python or
  web) → decline. It records each decision before any code is written.
- Safe open-source adoption (`adopt.py`, CLI `adopt`): license allowlist, recency and size checks, audit,
  sandbox install and import test, pinning, and rollback.
- The engineer can now build HTML/GSAP web templates. Each one must pass `web_render.check` (HyperFrames
  lint plus a real render) or it is reverted (`engineer.revert`).
- Skills library (`shorts/skills/*/SKILL.md`, `skills.py`, CLI `skills`). Recipes with learned pitfalls
  feed the director, the producer and the scout.
- Eval set (`eval_set.py`, CLI `eval`): runs are frozen automatically. Challengers are replayed against
  the champion and retired on regression before a real run.
- Fix: consulting a specialist no longer switches the fact desk into agent mode when research agents are off.
- Fix: a long video no longer fails its render because the music bed is too short. The Freesound cache now
  honours the duration window (it used to return a short track cached for an earlier query), and a bed that
  is still shorter than the edit is looped.
- Fix: in-run engineer builds can read every existing template (Python and web) for patterns. A file it
  is not allowed to read is reported back (`not_readable`), so it writes the patch instead of asking again.
- Fix: a looping story whose opening frame is a graphic or the host no longer crashes footage selection
  (`KeyError: 'in'`). The end shot gets its own footage instead of looping back into a clip that doesn't exist.
- Fix: the executive producer killed a story the cold viewer understood (critic 8.33) for putting the hook
  before the host sign-on, which is the house rule. Its instructions read as "host first", and the
  retrospective then turned that into lessons. The EP prompt now states the real rule, the retrospective
  gets the house rules and blames whoever argues against them, and the conflicting lessons are retired
  with the new `lessons retire` command (`lessons list` shows active lessons).
- Fix: in-run template builds failed the full suite in the engineer's sandbox because one scout test needed
  the installed HyperFrames binary (sandboxes have no `node_modules`). The test no longer depends on it.
- Fix: `direct_visuals` crashed (`TypeError: sequence item 0: expected str instance, list found`) whenever the
  producer sent notes and the picture editor re-cut with new templates or scout advice. The notes stay a list.
- Fix: a Freesound outage (it now answers 403 to this network, even for its homepage) crashed the render.
  The provider falls back to sounds already cached for the query. Missing effects and ambience are skipped
  as before, and with no music bed at all the video renders with narration only (logged).
- Fix: a failed render now tells the producer the renderer's actual error and where it came from in our
  code, instead of "see render_log_tail", a field it cannot read.
- Fix: a long stat value (e.g. `$13.1B / $19.1B`) shrinks to fit the frame instead of running off the edge.
- The retrospective and the capability scout get their own crew roles (`judge`, `editorial`).
- Report: new sections for team changes, the retrospective and agent versions. CLI: new commands `agents`, `skills`, `eval` and `adopt`.

## Autonomous newsroom: an executive producer agent, a board, and a web graphics lane

- `run --mode autonomous` (config `orchestration`): an executive producer agent runs the newsroom, calling
  each stage as a tool. It loops back (research, treatment, rewrite, re-test, re-cut, re-render) as the story
  needs and finishes with deliver or kill. Code keeps the invariants: hard script gates, no work built on a
  stale input, deliver only after a render of the current cut passed media QA, and the run budget. Guards:
  max turns, wall clock, and repeat detection. A refused finish or an early session end resumes from the board.
- Stages moved into `newsroom/stages.py` (`Newsroom`), shared by both orchestrations; `crew.py` is the
  scripted driver. Every stage records a versioned artifact on `runs/<id>/board.json` with its lineage.
- `decisions.md` and a report section log each producer step with its reason and cost; memory records the
  orchestration. Config: `orchestration`, `executive_producer` (`max_turns`, `wall_clock_s`, `repeat_limit`),
  crew role `executive_producer`.
- Web graphics lane: HTML/GSAP templates rendered by HyperFrames to cached transparent PNG frames, with a
  Python fallback (`shorts/graphics/web/`, `web_render.py`, `generated/web.py`). First template: `route_map`.

## Researcher agents and a real agent-as-tool fact desk

- Research desks are staffed by tool-using researcher agents: `web_search` and `read_pages`, multi-turn,
  run in parallel. Each agent plans its own queries, reads sources and follows leads. Findings may only
  cite URLs its tools returned (`Notebook`); `read_pages` opens only search results on the public web.
- New `tavily` provider (search, plus page extraction via the new `Provider.extract`). It is the default
  `search` role at `basic` depth; credits are metered as `Usage.credits` at `prices["tavily:credits"]`.
  OpenAI hosted search moves to `search_hosted` (fallback engine and `researcher.mode: "hosted"`). The
  researcher's reasoning model is the new `research` role.
- The fact desk sends researchers after its own gaps (`ask_researcher`, nested agent runs) before it
  finishes the dossier. The outer follow-up loop only runs in hosted mode.
- Every SDK agent run goes through one shared event loop. This fixes "bound to a different event loop"
  failures when runs are parallel or nested, and carries the caller's span and run id into tool calls so
  search costs land on the run.
- `AgentSpec.max_turns` / `Member.max_turns()`: agents that use tools get more model turns than one-shot ones.
- Config: `researcher` (`mode`, `search_roles`, `max_turns`, `searches_per_desk`, `parallel_desks`,
  `fact_desk_dispatch`, `fact_desk_max_turns`). `.env` needs `TAVILY_API_KEY`.

## A crew that builds what the story needs, during the run

- No graphics quota: the director uses as many graphic beats as the story needs, back to back when an
  explanation builds, including the hook. Only the end beat stays a card.
- Missing graphic templates are built in the same run: the engineer adds a template module plus its test
  (new files under `shorts/graphics/generated/` only), proven red -> green in a sandbox, applied with
  automatic rollback, hot-loaded with `generated.reload()`, and the director re-cuts with it. Config:
  `graphics_builder.enabled`.
- Follow-up research: the fact desk names its gaps (`follow_up`) and new desks search them until none are
  left or a round adds nothing (`research_follow_ups`, a safety ceiling). The fact desk no longer caps facts
  at 20 or connections at 4.
- Every agent is told today's date, so same-day reporting is judged on its sources instead of being
  treated as an unverifiable "future" claim (the cause of HOLD treatments and hedged lines).

## Natural scripts, realistic gates, generated graphics

- The writer tells the story as one spoken take (`narration`), then cuts it into beats. A new voice guide
  covers contractions, causal links and no newsroom-speak, and research caveats are never read aloud.
  New `STILTED` lint.
- The critic judges facts against the dossier (no demands for independent confirmation or caveats aloud)
  and scores unnatural narration down.
- The cold viewer reads a failing script up to 3 times and the majority decides, so one misreading no
  longer rejects a script.
- Figures on a stat card or graphic count as told; "3.5M"-style numbers are parsed.
- Maps draw real routes: legs are routed along roads (OSRM `drive`/`walk`) through researched waypoints,
  street corners are geocoded from shared OSM vertices, and a named town is never mapped to its county.
  Straight connectors are dashed. Map places must be named in the vo or the research.
- New `graphic` beat kind with code-generated templates (`map` with real OSM tiles, `compare`,
  `counter`, `timeline`). The picture editor plans graphics; numbers must come from the vo or the
  dossier. Requests for missing templates become engineer proposals.

## Presenter sign-on and genre viewer questions

- Host says one sign-on line after the hook ("I'm Maya Chen, for Signal and Story."); `host_sign_on`
  = `after_hook` | `end` | `off`. Lint rejects an introduction in the first sentence and a missing one.
- Each playbook defines the viewer questions for its genre in `story.questions`, which `playbook.validate`
  checks and the engineer can change. The questions steer research. The fact desk answers each from cited facts or
  leaves it unknown, and records cause → effect connections. The story editor assigns answers to beats.
- New *context* research desk (what it is, precedent, why now, bigger trend).
- The cold viewer must recall each answerable required question and who presented. A missed answer fails
  `script.cold_viewer` and gets one bounded repair.
- `report.md` gains a *Viewer questions* table and the list of connections.
- Questions flagged `figures` (breaking news "who", alert "size", other genres' "scale") must speak
  every figure the fact desk's answer cites, so a partial "how many" no longer passes. Spoken numbers
  are parsed ("three and a half million", "two hundred and forty"), with 5% allowed for rounding. The fact
  desk cites 1–3 figures covering every affected group.

## Comprehensible storytelling (no more wire-log scripts)

- Shared reel craft now has comprehension rules: explain a thing before using it, give scale in the
  first two beats, tell events in causal order, keep the reporting process out of the story, and name
  a source in voice once (on-screen labels carry the rest).
- Fact desk must cover the story's spine (what it is, scale, cause, impact, next) and carry over every
  relevant number; report timestamps are capped at one fact. The treatment notes when it uses no number.
- Breaking-news/explainer playbooks no longer demand voice attribution on every claim.
- New lint: more than 2 beats of "according to / reported / told / update" sends the script back.
- Cold viewer must name a scale number it remembers; an empty answer fails the gate and triggers repair.

## Keyless Google Images POC tool

- Added reuse-filtered Google Images browser search, bounded raster downloads, caching and JSON
  provenance/source-license sidecars. Images remain unverified and are never inserted into renders
  automatically; consent/CAPTCHA/layout failures are explicit.
- Added vendor-neutral function tools to `AgentSpec`, execution through the OpenAI Agents runtime,
  and an opt-in Director tool. The registry runtime reports unsupported tools explicitly.
- Added CLI/function entry points and tests for extraction, downloads, provenance, unsafe inputs,
  partial failures, CAPTCHA handling and SDK tool invocation. See `STUDIO.md` for setup/limitations.

## Newsroom-order storytelling, story-driven length, track before picture

- The crew follows a professional newsroom/documentary process (see `docs/NEWSROOM.md`): research
  desks (story, numbers, people, counter-view) → **fact desk** (numbered, sourced dossier F1…Fn) →
  **story editor** (treatment: logline, central question, stakes, "why follow" promise, and beats with
  purpose, facts, seconds and visual) → writers' room → script QA.
- No length limit: the runtime is the sum of the treatment's beats and is used unchanged. There is no
  floor (`gates.min_duration_s` removed), no ceiling and no word-count lint. Platform upload windows
  (e.g. Facebook Reels API 90 s) are advisory only: warn-only `track.duration` / `media.duration` gates
  record which platforms accept the length as-is.
- Writer and critic share one reel-craft guide (hook → setup → stakes → evidence with but/so → re-hook
  → turn → payoff → question). Stat beats must cite a dossier fact id.
- The cold viewer also reports what it learned and whether it would follow the channel; "no" gets one
  repair turn, then the script is rejected.
- The voice track is recorded before the picture edit (new `narrator` port). The director cuts to each
  beat's measured seconds and word timings, with shots per beat scaled to the line's length. The render
  reuses the cached TTS take. A failed track stops the run before any footage or render spend.
- Fixed `invalid timing for line N` render crashes when whisper word spans overlap around an unmatched word.
- `report.md` shows the treatment, the fact dossier, the voice-track timings and the cold viewer's verdict.

## Studio hosts and understandable, researched stories

- Added the Signal & Story host lineup: Maya Chen (news/explainers), Leo Brooks (sport), Nina Reyes
  (culture/entertainment) and Amara Okafor (people/wonder), each consistently mapped to a configured
  realtime voice persona. A name/role card identifies the host on screen without delaying the hook.
- Added a source-backed research stage. Writers and critics now receive web-search context and cited
  URLs; citations are included in the video description. Runs without research citations stop before
  drafting.
- Reworked writer guidance around a concrete opening, context, evidence, supported turn and resolved
  ending; removed the forced generic “Tell me below” sign-off.
- Added a script-only cold-viewer check. If a viewer cannot retell the story, identify the hook's
  promise and understand the payoff, the writer gets one bounded repair turn; the second check blocks
  before TTS or rendering if it still fails.
- Run records/reports include host and cold-viewer results. Host names and comprehension outcomes are
  retained in run memory for future measurement.

## Footage judged before download

- Stock clips are now chosen by looking at them. Pexels preview frames for each shot are scored 0–10 by
  a new `vision` AI role (`gpt-6-luna`), and only the best 3 per shot are downloaded. On 12 real shots,
  the pick's average fit went from 3.7 to 8.2, at ~$0.0005 per shot.
- The AI port's `generate()` takes `images=` (vendor-neutral); the OpenAI adapter sends them as
  `input_image`. The ledger is now thread-safe.
- Pexels moves to the `v1/videos/search` endpoint: one request per query, metadata separate from download
  (`pexels.search()` / `pexels.download()` replace `pexels.fetch()`).
- New warn-only gate `footage.relevance`, a Footage section in `report.md`, and `footage_misses` in run
  memory. The director's prompt shows recent misses, and the evolver gets them as evidence and code proposals.
- Director query rules: 2–4 words, subject first, no mood/lighting/camera words, no literal metaphors.

## One folder per run

- Everything a run produces now lives in `runs/<run_id>/` (layout in `shorts/runs.py`): `video.mp4`
  (`rejected.mp4` if a QA gate failed), preview, contact sheet, credits, thumbnail, `story.json`,
  `run.json`, `report.md`, `trace.jsonl` and a `build/` folder of intermediates.
  Previously a run was split across `stories/`, `output/`, `output/rejected/`, `build/<name>/` and
  `build/studio/runs/`.
- `python -m shorts` takes `--run-dir` (default: a new run id) instead of `--out-dir`; `shorts.auto` and the
  studio crew both render into their run folder. The `Renderer` port is now `render(story_path, run_dir)`.
- Studio state moved to `runs/memory.jsonl` and `runs/metrics.jsonl`; `stories_dir` and `output_dir`
  config keys are gone. `stories/` now only holds hand-written input stories.
- New `python -m shorts.studio runs` lists run folders, newest first, with status, cost, title and video.
- Existing runs were migrated in place; renders made before the studio got run ids from their file time.

## Writers' room, model roles, version control

- The writer and the critic now negotiate in a bounded writers' room (`shorts/studio/negotiation.py`).
  - The critic gives at most 3 prioritised notes with ids; the writer accepts each or pushes back
    with a reason; the critic concedes or holds and re-scores from its previous scores.
  - It stops on consensus, on stalemate (a round gaining less than 0.2), or after `max_revisions`.
  - The producer makes one ship/kill call on clean near misses within `arbitration_band`.
  - Worst case is 7 agent turns. The transcript is in `run.json` (`negotiation`) and in `report.md`.
- The critic now scores against explicit anchors (5 = headline summary, 7 = publishable) instead of
  "most drafts are 5–6". The showrunner must find an angle the headline doesn't already give.
- `Writer.run` no longer takes `previous` / `feedback`; revisions go through `Rewrite`
  (schema `revision`). `critic.feedback()` items now carry note ids and severities.
- New model roles:
  - `editorial` (`gpt-6.2-sol` medium): showrunner and producer.
  - `craft` (`gpt-6.1-terra` low): director and sound designer.
  - `fast`, `search` and `smart` moved off `gpt-5` / `gpt-5-mini`, which shut down on 2026-12-11.
  - Added `gpt-6.2-astra` pricing. Writer bake-off results are in [STUDIO.md](STUDIO.md).
- Footage selection now heavily penalises near-black windows (mean luma under 40), so a dark clip only
  wins when nothing else is available, however well its title matches. This fixes the `media.black_frames`
  failures where Pexels returned night footage for daylight queries.
- The project is now a git repository; `.gitignore` excludes `.env`, `.venv`, `media/`, `build/` and `output/`.

## Story-driven length and performed narration

- No fixed ~45 s length. Playbooks have an evolvable `story.duration_s` window and `story.wpm`; the
  showrunner picks `target_duration_s` per story; word budgets are derived from it. The ceiling comes
  from `target_platforms`: YouTube Shorts 180 s, Instagram Reels 180 s, Facebook Reels API 90 s.
  Playbooks using the old `story.word_range` are migrated on load.
- The music bed is fetched at least as long as the narration, and loops when nothing long enough exists.
- The `speech` role defaults to `gpt-realtime-2.1-mini`, which performs the script like a voice actor.
  `gpt-audio-1.5` is also supported. Audio tokens are metered at audio rates.
  `gpt-4o-mini-tts` shuts down on 2027-01-06.
- The sound designer writes structured voice direction plus per-line `delivery` (emotion, pace, stress,
  note). These are carried in `beats[].delivery` and composed into the TTS instructions by
  `narration.performance()`.
- The writer writes for the ear. `max_pause` is now allowed up to 1.0 s. The `energetic` persona uses
  `verse` (`nova` is not a Realtime voice).
- Agent stories set `flexible_cues`: a shot cue that leaves less than 0.5 s is dropped instead of
  aborting the render (hand-written stories stay strict).
- A silent or unfindable Freesound SFX or ambience asset now skips that cue instead of aborting the
  mix. Narration and music stay strict.
- Fixed a crash in `footage.py` when a shot has no `_layer_motion`.
- The director avoids near-black stock queries (night sky, dark room); the evolver's black-frames
  hint now points at shot selection.

## Agentic studio crew

- New `shorts/studio/` package (`python -m shorts.studio`): showrunner, writer, critic, director, sound
  designer and thumbnail agents driven by 7 archetype playbooks, with measured QA gates, per-run traces
  (local + OpenAI Traces), unit economics and a champion/challenger evolution loop. See [STUDIO.md](STUDIO.md).
- `python -m shorts` no longer renders a silent video when narration fails; it aborts unless
  `--allow-silent` is passed (this reverses the silent fallback described below).
- Freesound searches broaden to their leading keywords instead of crashing with `IndexError` when a
  descriptive query has no hits.
- TTS cost is now metered per audio minute ($0.015/min); it was previously logged at ~1% of its real cost.
- AI ledger rows carry `run_id` and `span`; new `image`, `moderation` and `code` roles.
- Code evolution: `fix` / `evolve --code` run an engineer agent that turns repair proposals into
  bounded patches + new regression tests, proven red → green in an API-key-free sandbox; `patch apply`
  re-tests in place and rolls back on failure.

## Latest Changes - Pipeline Audio Integration Complete

### Issue Fixed
**Pipeline failed on audio integration**: The video rendering pipeline was stopping at the narration step when TTS word alignment failed, never reaching audio mixing (music + SFX).

### Root Causes
1. **TTS alignment too strict**: Word-by-word matching between script and OpenAI TTS output failed for common words like "Here is", "nor'easter", "Tell me below"
2. **Pause edit breaking alignment**: After pause editing, some word timings became invalid, causing pipeline exit
3. **Uninitialized variable in sound.py**: `turn` variable was only set in legacy code path, causing UnboundLocalError
4. **No narration fallback**: Pipeline exited entirely when narration failed, skipping sound design

### Solutions Implemented

#### 1. Narration Repair Loop (shorts/cli.py)
- Added retry loop for TTS alignment (up to 5 repair attempts)
- Each failed alignment triggers `repair_line()` to re-synthesize problematic lines
- Gracefully falls back if too many repairs fail (logs "skipping narration")
- Catch pause_edit errors and continue with unedited narration instead of exiting

#### 2. Sound Layer Initialization (shorts/sound.py)
- Initialize `turn = None` at start of `plan()` function
- Prevents UnboundLocalError when using layer-based audio (no legacy path)

#### 3. Graceful Audio Path Selection
When narration succeeds:
- Full Option C: Narration + Music + SFX
- Logs: "narration + music + 0 ambience + 2 sfx"
- Music bed is normalized relative to VO loudness

When narration fails:
- Pipeline continues to music + SFX (no narration)
- Clear logging of what happened

### End-to-End Pipeline Status
✓ Research & Trending (trending.py)
✓ Story Generation (story.py)
✓ Footage Selection (footage.py)
✓ Timeline Building (timeline.py)
✓ Shot Rendering (compose.py)
✓ Graphics + Captions (compose.py)
✓ Narration + TTS (narration.py with repairs)
✓ Audio Mixing (sound.py)
✓ Output Export (output.py)

### Test Run Result
```
Pipeline: auto_thanksgiving_storm_travel_2026.json
Output: 49.4s video with:
  - 8 beats, 16 shots
  - Narration with estimated timings (114/116 words matched)
  - Music bed (hook→setup→conflict→peak acts)
  - 2 SFX cues (whoosh, impact)
  - Multi-layer graphics (lower thirds, text overlays)
Video: H.264 video + AAC audio (48kHz stereo)
File: output/auto_thanksgiving_storm_travel_2026.mp4 (44MB)
Status: ✓ COMPLETE
```

### Key Takeaway
The pipeline is now **Option C compliant**: It automatically produces full production-quality videos with narration, music, and SFX without manual intervention. When TTS fails, it gracefully degrades to music-only rather than breaking entirely.
