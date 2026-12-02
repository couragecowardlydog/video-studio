# Studio: a self-evolving creative crew

`python -m shorts.studio` turns a trending topic into a finished vertical Short using a crew of AI
agents. Each trend type gets its own storytelling, editing and sound playbook. Every run is measured
(quality gates, cost, traces), and the crew improves its own playbooks over time.

```
trend ─► Showrunner ─► Research desks ─► Fact desk ─► Story editor ─► Writers' room ─► Cold viewer
         (archetype,   (story, numbers,   (numbered,    (treatment:     writer ⇄ critic   (retell, learned,
          host, angle)  people, counter)   sourced F1…)  beats, runtime) cites fact ids    worth following?)
  ─► Sound designer ─► Voice track ─► Director (picture editor) ─► Assembler ─► Renderer ─► QA gates
     (voice/music)    (TTS first,     (cuts shots to measured      (story JSON) (reuses the
                       timings)        beat seconds)                             cached take)
```

The order copies professional newsrooms and documentary teams; see [NEWSROOM.md](NEWSROOM.md) for the
process, its sources, and a role-by-role comparison.

## Commands

| Command | What it does |
|---|---|
| `python -m shorts.studio run` | Full run: discover a trend, then deliver a video or reject it with reasons |
| `run --topic "…" --archetype explainer` | Cover a given topic, optionally forcing an archetype |
| `run --no-render` | Stop after the story JSON. No TTS or render spend, useful for testing playbooks cheaply |
| `run --mode autonomous` | An executive producer agent runs the newsroom (see [Autonomous newsroom](#autonomous-newsroom-executive-producer)); default is the `orchestration` config |
| `run --mode lean` | The standard-work line: one pass per step, stops for your script approval before voice/render ([LEAN.md](LEAN.md)) |
| `approve <run_id>` / `reject <run_id> --note "…"` / `resume <run_id> [--continue]` | Carry a lean run on: approve the script, send it back with a note, or resume after a failure or cost andon |
| `lean-report <run_id>` | A lean run's standard vs actual cost per step |
| `lab build\|review\|backlog\|history` | The lab, kept apart from production: build queued graphics, batch-review runs ([LEAN.md](LEAN.md#the-lab)) |
| `report <run_id>` | Print the human-readable report for a run |
| `stats` | Unit economics across all runs |
| `metrics <run_id> --views N --avg-view-pct P` | Record audience results, which then drive evolution |
| `evolve [--no-propose] [--code]` | Judge challengers, propose new ones, write code-fix proposals; `--code` also has the engineer draft patches |
| `fix <proposal.md>` | Engineer agent: proposal → bounded patch + new regression test, proven red → green in a sandbox |
| `patch list \| show <id> \| apply <id> \| reject <id>` | Review engineer patches; `apply` re-runs the suite and rolls back on failure |
| `playbooks` | Champion and challenger version for each archetype |
| `agents` | Each agent's craft version (champion/challenger), active lessons and trial specialists |
| `lessons list [--agent writer] \| retire <id> --reason "…"` | Active lessons per agent; retire one by hand (e.g. it contradicts a house rule) |
| `skills` | The skills library: every graphic, web template and tool with its recipe and pitfalls |
| `eval [--key writer] [--version N] [--cases K]` | Replay frozen cases with a challenger craft vs the champion; prints the verdict |
| `adopt check\|install\|list\|rollback <pypi\|npm> <name> [--why …] [--module m]` | Vet and adopt an open-source package safely (or undo it) |

## Google Images POC (keyless, opt-in)

The Google Images browser adapter searches with the Creative Commons filter (`tbs=sur:cl`),
opens the result previews and downloads original raster images rather than Google thumbnails.
It needs no API key or paid search service. It is an experimental browser integration, not a
supported Google API: DOM changes, consent screens and CAPTCHA can stop it. It never uses
proxies, solves CAPTCHA or submits consent automatically.

```sh
.venv/bin/python -m pip install 'playwright>=1.50'
.venv/bin/python -m playwright install chromium
.venv/bin/python -m shorts.providers.google_images "solar panels wikimedia commons" --limit 2
```

`--output media/google_images/poc` sets the download directory; `--headed` shows the browser.
Each normalized PNG has a JSON sidecar retaining the original image URL, source page, search URL,
retrieval time, dimensions and license links/author reported by the source page when available.
Source-metadata failures are explicitly marked `unavailable`. License links may concern page text
rather than the image; neither the reuse filter nor a link proves the image is cleared.
All images remain `license_status: unverified` pending review of image-specific terms/attribution.

Python entry point:

```python
from shorts.providers.google_images import download_google_images

result = download_google_images("solar panels", "media/google_images", limit=2)
# result: {query, status, images, errors, license_status}
```

Statuses distinguish `ok`, `partial`, `failed` and `no_results`. Search/browser failures raise
`ImageSearchError`; bad inputs raise `ValueError`. The CLI exits nonzero unless every requested
download candidate succeeded and at least one image was downloaded. Downloads use public HTTPS,
validate redirects/content, limit responses to 20 MiB and images to 32 megapixels, and cache validated
PNGs by original/source URL. Search is bounded to 1-10 candidates per call.

To expose `download_google_images` as a callable tool to the Director, merge this into `studio.json`:

```json
{
  "adapters": {"runtime": "openai_agents"},
  "google_images": {"enabled": true, "output_dir": "media/google_images"}
}
```

It is **off by default** and does not change stock shots or insert unverified images into the render.
Selected paths/source URLs can appear in the Director's `style_note` for review. The registry runtime
explicitly rejects function tools rather than silently ignoring them. Other agents can reuse
`google_images_tool(output_dir)` through `AgentSpec.tools`. The tool's output directory is chosen by
application configuration, not by model input.

Responsibilities are separate: `ImageSearch`/`ImageDownloader` protocols, `GoogleImagesSearch`,
`LocalImageDownloader`, the injected `ImagePipeline`, and a vendor-neutral `AgentTool` converted by
the SDK runtime. Google can be replaced without changing downloading or agent execution.
There is no search API fee; browser compute/bandwidth and the agent's existing model calls still cost
resources. No asset license purchase is made.

Live validation: Google's page worked in the integrated browser and originals were downloadable.
The standalone headless browser received a CAPTCHA and correctly stopped; unattended Google search
is therefore **not confirmed operational** in this environment.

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

## Story length (no limit)

The story decides its length, and nothing clamps, trims or rejects it (`shorts/studio/length.py`).

1. Each playbook's `story.duration_s` is a typical range shown to the story editor as context, and
   `story.wpm` is the speaking rate. Both are evolvable, and neither is enforced.
2. The story editor writes a treatment that gives each beat the seconds its job needs. The runtime
   is the **sum** of those beats (53, 67, 72, 81, 140 s… whatever the material carries) and is used
   unchanged. There is no floor, no ceiling and no per-archetype quota.
3. The writer gets an estimated word count as guidance. The lint has no word-count check.
4. Platform upload windows are **advisory**. After the voice is recorded (`track.duration`) and on the
   final file (`media.duration`), a warn-only gate notes which target platforms accept the length
   as-is. A story longer than one platform's API window is still delivered; publish it manually there.

Platform upload windows (`platforms` in `studio.json`, used only for that advisory):

| Platform | Upload window | Notes |
|---|---|---|
| YouTube Shorts | up to 180 s | |
| Instagram Reels | up to 180 s | Longer uploads are allowed (the API accepts up to 15 min), but Reels over 3 min aren't recommended to non-followers |
| Facebook Reels | 3–90 s via API | Manual uploads have no cap |
| TikTok | up to 600 s | Not targeted by default |

The music bed is fetched at least as long as the narration plus an 8 s tail; when the library has no
such track, a shorter one is looped.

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

### Natural voice and realistic gates

The parade scripts failed for reasons the writer couldn't see: they read the research's caveats aloud
("Those aren't counts of people affected"), filled every planned beat like a form, and over-answered.

- **Narration first.** The writer's schema has a `narration` field before `beats`: it writes the whole
  story as one spoken take (the way a friend would tell it), then cuts it into beats, each `vo` the next
  one or two sentences unchanged. The `VOICE` guide in `team/writer.py` asks for contractions, varied
  sentence length, facts joined by cause ("so", "but", "which is why") and no newsroom-speak. The
  dossier's scope notes are for the writer, never read aloud. The treatment is "the plan, not a form".
- **Lint.** `script.STILTED` sends back caveats and wire phrases read aloud ("aren't counts of",
  "the reported total", "it remains to be seen", "according to reports", "slated to").
- **Critic.** Clarity is ≤5 when it doesn't sound like a person talking. Factuality is judged against
  the dossier: the critic never demands independent confirmation or caveats aloud. A figure list belongs
  on a stat card.
- **Cold viewer majority.** One misreading no longer kills a script. A failing first reading is read
  again (`READINGS` = 3) and the majority decides (`cold_viewer.clear`). `run.json` shows `"readings": "2/3 clear"`.
- **Numbers on screen count.** A "how many" answer is told when its figures are spoken *or* shown on a
  stat card or generated graphic (`questions._told`), and "3.5M"-style numbers are parsed.
- **Today's date.** Every agent's instructions start with today's date (`team.dated`), so same-day
  reporting isn't treated as "future-dated" and put on hold.

## Autonomous newsroom (executive producer)

Two orchestrations share the same stage code (`shorts/studio/newsroom/stages.py`):

- `scripted` (default): the fixed order above, each stage once, stopping at the first unusable result.
- `autonomous` (`run --mode autonomous` or `"orchestration": "autonomous"`): an **executive producer** agent
  (`team/executive_producer.py`) runs the newsroom. The specialists are its tools: `commission`, `research`
  (full line-up or named desks with one task each), `fact_check`, `write_treatment`, `write_script`,
  `revise_script`, `test_script`, `plan_sound`, `record_voice`, `direct_visuals`, `render_video` and
  `read_artifact`. It decides the order, sends work back with concrete notes (more research, a new
  treatment, a rewrite, a re-cut) as often as the story needs, and finishes with `deliver` or `kill`.

**The board.** Every stage puts a versioned artifact on `runs/<id>/board.json` (`brief@1`, `script@3`,
`cut@2`, ...) recording which versions it was made from. The producer sees compact summaries and ids and
reads a full artifact only when it asks, so its context stays small over a long run.

**What code still owns** (the producer cannot override it; a refused call explains what to do instead):

- hard script gates (lint, unsupported claims, moderation) block voice, cut and render;
- nothing is built on stale work: a voice from an older script, a cut from an older voice or a render of an
  older cut is refused with the step that refreshes it;
- `deliver` is refused until a render of the current cut passed media QA; a refused finish resumes the
  producer from the board (up to 3 times), otherwise the run ends `unfinished` and any video is rejected;
- the run budget (`run_budget_usd`) is final.

The critic's score and the cold viewer are evidence the producer acts on, not stop signs.

**Runaway guards** (bounds on the loop, not on the story): `executive_producer.max_turns`, `wall_clock_s`,
and `repeat_limit`: the same call with the same inputs and nothing new on the board is refused as "no
progress" (a failed call may be retried once). If a session ends early (max turns, provider error) the
producer resumes from the board.

Every tool call is a `tool.<name>` span and a line in `runs/<id>/decisions.md` with the producer's reason,
the outcome and the cost so far; `report.md` gets an "Executive producer" table.

## Generated graphics (maps, comparisons, counters, timelines)

Not every line should be stock footage. When the narrator says where it happens, compares two numbers,
gives a big figure or walks through dates, the picture editor can set a beat's kind to `graphic` and fill a
small spec. The renderer draws it in code, timed to the words. The templates live in
`shorts/graphics/generated/`:

| Template | Draws | Items |
|---|---|---|
| `map` | Real OpenStreetMap map; pins drop on each labelled place; the route follows real roads | 1–8 `place` (+ `label`) |
| `compare` | Bars grow to each value; highlighted bar in red | 2–4 `label`, `value`, `display` |
| `counter` | One big number counts up | 1 `label`, `value`, `display` |
| `timeline` | Dated steps light up; the step that changed pulses | 2–5 `when`, `label` |

**Routes are real routes.** Set `route` to:

- `drive` or `walk`: the path is routed along real roads (OSRM car/foot routers on `routing.openstreetmap.de`)
  through every item in order. Unlabelled items are invisible waypoints, so a researched route is traced turn
  by turn. The parade goes Central Park West and West 77th Street → Columbus Circle → Central Park South and
  6th Avenue → 6th Avenue and West 34th Street → Macy's.
- `straight`: only joins two places, drawn **dashed** so it never looks like a route.
- `none`: pins only.

If routing fails, the leg is drawn dashed too. Places may be street corners ("A and B, City"): Nominatim
can't geocode corners, so `osm.intersection` fetches both streets' segments and takes the vertex they share
(within 30 m). Streets that don't meet give no point, never a guess.

Spec (one shape for every template): `{"template", "title", "note", "highlight", "route", "items":
[{"label", "value", "display", "when", "place", "cue"}]}`. `cue` is the vo phrase at which the item appears.

**Truth rules.** `director.apply` keeps a graphic only if:

- its template validates (`generated.problems`);
- every cue is spoken in the beat;
- every number shown is in the vo or the dossier's figures (an invented or re-rounded number drops the graphic);
- every map place (each street of a corner) is named in the vo or the dossier, with "Sixth" = "6th", so an agent
  can't invent a waypoint;
- it is not the end beat (the end card carries the closing question). There is no quota: the director uses
  as many graphic beats as the story needs, back to back when an explanation builds, and the hook may be one.

Dropped graphics fall back to footage, with a note. Maps are geocoded from the place names, never guessed;
a named town is not mapped to its county (`osm.best`). Geocodes, routes and tiles are cached in `media/maps/`, and
the frame credits "© OpenStreetMap contributors". If OSM is unreachable, the map draws a schematic, so a
render never fails.

**Reusable and self-extending, during the run.** The registry auto-imports every module in the package, so
the director's catalogue (its schema is rebuilt per call), story validation and the renderer pick up a new
template as soon as its file exists. When a line needs a graphic no template draws, the director cuts
footage for now and files a `graphic_requests` entry (also logged to `evolution/graphic_requests.jsonl`).
The same run then builds it (`graphics_builder.py`, on by default via `graphics_builder.enabled`):

1. the request becomes `evolution/proposals/graphic_<name>.md` carrying the `Template` contract;
2. the engineer writes the template plus `tests/test_evolved_<name>.py` under in-run bounds - it may only
   **add** files under `shorts/graphics/generated/`, never edit existing code;
3. the patch must be red -> green in a sandbox with the full suite passing, then is applied in place (the
   suite runs again; any failure rolls it back);
4. `generated.reload()` loads it and the director re-cuts with it (`stage.direction_recut`).

A failed or declined build changes nothing: the footage stays. The template remains in the library for
every later run. Engineer spend has its own trace under `evolution/patches/<id>/`; `report.md` lists each
build with its cost.

**Add one by hand.** Add a module with a `@register`ed subclass of `base.Template` that sets `name`,
`purpose`, `use_when`, `item_fields`, `min_items`/`max_items`, `numeric` and an `example`. Draw it in
`setup()` / `draw(canvas, f)`, time items with `self.cue(item, default)`, and return the moment it stops
moving from `settled()`. `GeneratedGraphicsTests` renders every template's example.

**Web graphics lane (HTML + GSAP via HyperFrames).** Animated graphics can also be written as web pages:
`shorts/graphics/web/templates/<name>/` holds `template.json` (the same contract fields plus a Python
`fallback` template), an optional `prepare.py` (Python data prep, e.g. geocoding and the basemap) and
`index.html`, a paused GSAP timeline registered as `window.__timelines["main"]` that reads its data from
the composition variables. `web_render.py` stages an offline project (GSAP vendored, no CDN), renders a
transparent 1080×1920 PNG sequence with `hyperframes render --format png-sequence`, and caches it by content
hash in `media/web/`. Templates register as `Web_<name>` and are drawn by compositing the frames, so the
compositor is unchanged. If Node/HyperFrames or the browser is unavailable, or the render fails, the
`fallback` Python template draws instead. `route_map` (route reveal with a glowing head, bouncing pins,
labels and a camera move) is the first. Setup: `cd shorts/graphics/web && npm install` (the first render
downloads a headless Chrome unless a system Chrome is found).

## Models: right model for the job, at the right price

Each crew member uses an `ai.json` role, so the model behind it is a config change. These are the
defaults (prices per 1M input/output tokens). Since December 2026 every text role runs on `gpt-6-luna`, the
cheapest current model, to keep a reel near $0.29 until the pages monetize. Each row names the model it replaced; switching back is one
`ai.json` edit away:

| Role | Model | Used by | Why |
|---|---|---|---|
| `editorial` | `gpt-6-luna` medium ($0.10/$0.50) | showrunner, producer | Topic, angle, ship/kill. Was `gpt-6.2-sol`; moved to the cheapest model until the pages monetize. |
| `creative` | `gpt-6-luna` medium | writer | Was `gpt-6.1-terra`. The script gates (lint, factuality, moderation, critic floor, cold viewer) still decide what ships. |
| `judge` | `gpt-6-luna` low | critic, evolver | Was `gpt-6.2-sol`. Now the same model as the writer, so watch for self-preference in the critic scores. |
| `craft` | `gpt-6-luna` low | director, sound designer | Was `gpt-6.1-terra`. |
| `code` | `gpt-6.2-sol` medium | engineer | OpenAI's recommended tier for bug fixes in an existing codebase. |
| `vision` | `gpt-6-luna` low, detail high ($0.10/$0.50) | footage judge | Scores stock-clip preview frames per shot, ~$0.0005 a shot. In a 12-shot test it re-scored itself within ±0.8 and picked the same top clip as Terra at 1/7 the price. |
| `fast` | `gpt-6-luna` low ($0.10/$0.50) | utilities | Small, repeatable jobs. |
| `research` | `gpt-6-luna` medium ($0.10/$0.50) | researcher agents | Plans queries, reads pages, writes cited findings. Most input is cached page text, so a desk's reasoning costs ~$0.01. |
| `search` | Tavily `basic` (1 credit, $0.008) | researchers' `web_search` / `read_pages` tools | A search engine built for agents: ranked pages with the matched passage; extraction is 1 credit per 5 pages. |
| `search_hosted` | OpenAI hosted web search, `gpt-6-luna` | `researcher.mode: "hosted"`, fallback engine | A model writes a cited answer per desk; used when tools can't run or Tavily is unavailable. |
| `smart` | `gpt-6-luna` medium | legacy `python -m shorts --auto` | Replaces `gpt-5`. |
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
| | words (warn only, recorded) | no limit |
| | critic weighted score | ≥ 7.0, or ≥ 6.25 if the producer ruled "ship" on a clean near miss |
| | unsupported claims | 0 |
| | cold viewer (script-only retell, clear opening, ending payoff) | all required |
| | cold viewer would follow the channel (learned something specific) | required |
| | cold viewer remembers a number that shows the story's scale (not a clock time) | required |
| | "how many / how big" questions: every figure the dossier answer cites is spoken | required |
| | no wire-log narration: at most 2 beats with "according to" / "reported" / "told" / "update" (lint) | required |
| | stat beats cite a dossier fact id (lint) | required |
| | critic blocker notes (factual, legal, comprehension) | 0 |
| Voice track (before picture edit) | `track.ok` TTS recorded (required); `track.duration` notes which platforms accept the length (advisory) | `track.ok` required |
| | moderation (`omni-moderation-latest`, free) | not flagged |
| Media (measured with ffprobe/ffmpeg) | has audio / has video | required |
| | mean loudness | ≥ −40 dB |
| | silent share | ≤ 35% |
| | duration (warn only) | any length; notes which target platforms accept it as-is |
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
does not interrupt the first line with a generic introduction. The host also says one spoken sign-on line, *"I'm Maya
Chen, for Signal and Story."*, placed right after the hook by default (`host_sign_on` in the studio
config: `after_hook`, `end` or `off`). Lint rejects a script whose first sentence is the introduction, or
one that leaves the introduction out. The host gives the script a consistent
point of view, but is a fictional studio presenter, not a real journalist or witness; it may not
claim to have witnessed events or invent personal experiences.

The story is no longer written from headlines alone. After the showrunner chooses an angle, each research
desk is staffed by a **researcher agent** (`team/researcher.py`, `researcher.mode: "agent"`): an OpenAI
Agents SDK agent with two tools, `web_search` (the `search` role, Tavily by default, falling back to OpenAI
hosted search) and `read_pages` (full text of up to 5 result pages per call). It plans its own queries,
reads primary sources for exact figures, follows leads, cross-checks key numbers and stops when its desk is
answered, then returns findings that each cite a URL. Desks run in parallel (`parallel_desks`). Every URL the
tools return is logged in the run's `Notebook`; a finding citing any other URL is dropped, and `read_pages`
only opens URLs a search returned (no invented sources, no fetches outside the public web). The writer and
critic see the cited notes; the links go into the published description. If research returns no cited
findings, the run stops before script generation. When the runtime can't execute tools, the fixed loop of
one hosted search per desk (`mode: "hosted"`) runs instead.

Costs, measured on the parade story: one desk made 10-20 searches and read 5-10 pages. The search engine is
nearly all the cost (about $0.008 a search, $0.008 per 5 pages); the agent's own reasoning was about $0.01
a desk. `searches_per_desk` (default 10, `null` = no cap) is a budget the agent sees after every search;
`max_turns` (24) bounds the tool rounds.

**Agent patterns in use.** Specialists, not a chat between agents: each crew member is an SDK agent with a
strict output schema, traced in OpenAI Traces. Tools: researchers search and read; the fact desk calls
researchers as a tool (agent-as-tool, nested runs); the director may call Google Images; the engineer builds
graphics mid-run. The newsroom order (research -> facts -> treatment -> script -> QA -> voice -> picture) and
the writer/critic negotiation stay in code (`crew.py`, `negotiation.py`): those are editorial policy with
hard gates, so they are not left to a model's routing choice. Every agent run shares one event loop
(`openai_agents_runtime._Loop`), which is what lets runs go in parallel and nest.

After the writer/critic room, a separate cold-viewer agent sees only the spoken lines. It must return a
plain-language retelling, identify the opening promise and its ending payoff, and report no confusion.
If it finds a gap (or script lint fails), the writer gets one bounded repair turn and the script is
checked again; otherwise `script.cold_viewer` blocks before TTS/render spend.

**Viewer questions.** Each playbook carries `story.questions`: the 5–7 questions that genre's viewer
asks, such as where, why, who is affected and what it means for me. They are listed in
`shorts/studio/questions.py`, and the seed playbook or a default set fills them in when they're missing.
The questions feed into the five standing research desks (story, *context*, numbers, people, counter).
The fact desk then closes what is still missing (an unanswered question, an unsourced figure, a cause
nobody explained). With researcher agents it sends a researcher after each gap itself (`ask_researcher`,
`researcher.fact_desk_dispatch`) and builds the dossier from their notes in the same turn; whatever it lists
in `follow_up` afterwards was tried and is genuinely open, and is recorded in the run notes. In hosted mode
each `follow_up` gap becomes a follow-up desk and the fact desk rebuilds the dossier, repeating until no
gaps are left or a round answers nothing new (`research_follow_ups` is only a safety ceiling, default 3;
`null` removes it). The fact
desk answers each one from cited facts and records the connections between facts. An answer without a
surviving fact is blanked, so it counts as unknown. The story editor puts each answer in a beat, and the
cold viewer, who sees only the spoken lines, must say it back. A required question that the dossier
answers but the viewer didn't hear fails `script.cold_viewer`. A question flagged `"figures": true`
(who is affected and how many, how big) must also speak every figure its dossier answer cites. Naming
11,000 parade participants while dropping 3.5 million spectators and 34.3 million TV viewers fails. The check
is deterministic: it reads written or spoken numbers ("three and a half million") from the narration
and allows 5% for rounding. `report.md` shows a *Viewer questions* table (question | researched answer |
facts | heard, plus any numbers not spoken) and the connections. The writer must open with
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

## Publishing to Facebook

Every mode (scripted, autonomous and the lean line) ends with a **publish** step once the video has passed media QA.
A failed post never unmakes a delivered video: it is recorded on the run (`run.json` → `publish`) and retried
with `python -m shorts.studio publish <run_id>`.

1. The **publicist** agent (`team/publicist.py`, role `craft`, about $0.003 per video) writes the title (under 90
   characters, subject and stake first), 2-4 description lines (the first ~125 characters carry the hook), a
   comment-worthy question, 3-5 hashtags and the one place the story is about. It sees only the script and the
   fact dossier.
2. Code makes the post safe (`publish.py`): any number that is not in the script or facts is removed (a bad title
   falls back to the script's own); reach-bait tags (`fyp`, `viral`, ...) are dropped; the set is bounded and always
   ends with the channel tag; the sources are named as domains.
3. The **Facebook adapter** (`adapters/facebook_reels.py`) posts a 3-90 s video as a Reel (start, upload, finish with
   `title`, `description`, `place` and `is_ai_generated`). Reels cannot be longer than 90 s through the API, and a
   reel has no length cap here, so a longer video is posted as a regular Page video with the same text instead of
   being cut. Nothing is retried after the finish call, so a flaky network cannot double-post.

Credentials: `META_PAGE_ID` and `META_PAGE_TOKEN` in `.env` (a Page token with `pages_manage_posts`); a page names its own (`docs/PAGES.md`).

| Setting (`publish` in `studio.json`) | Meaning |
|---|---|
| `enabled` | `false` never posts |
| `mode` | `PUBLISHED` posts; `DRAFT` leaves it in the Page's drafts for a look first |
| `ai_disclosure` | Off by default. `true` sets Meta's own AI label on the reel (a platform flag, not text in the post). Meta asks for it on realistic synthetic media and may add a label itself when it detects one, so leaving it off is your call and your account's risk |
| `places` | `{"los angeles": "<place page id>"}`. Facebook's place search is closed to apps, so a place is tagged only when its id is listed; otherwise the place goes into the text and hashtags |
| `max_hashtags`, `channel_hashtag`, `sources_in_description` | Tag count, your channel tag, how many source domains to name |

```
python -m shorts.studio publish <run_id> --dry-run   # write the post, print it, send nothing
python -m shorts.studio publish <run_id> --draft     # upload to the Page's drafts
python -m shorts.studio publish <run_id>             # post (never twice unless --force)
```

Reach comes from what Facebook can read: the title, the first lines, the tags and the place. The Reels API has no
audience-targeting field, so there is none; who sees it is Facebook's call from those signals and from watch time.
The API allows 30 posts per Page per rolling 24 hours (not enforced here).

## Unit economics

Every AI call is metered in `build/ai_usage.jsonl` (tagged with `run_id` and `span`) and rolled up
per span. Guards, cheapest first:

1. Weak topics stop after the showrunner (about $0.003).
2. Weak scripts stop before TTS or rendering.
3. A projected render-plus-thumbnail cost is checked against `run_budget_usd` before any audio is generated.
4. The registry's `daily_budget_usd` (in `ai.json`) caps the whole day.

`stats` reports cost per delivered video, cost per video minute, waste (spend on undelivered runs, rework
stages and orchestration overhead), first-pass yield, cost by stage (exclusive, summing to the run total, with
engineer builds counted against the video that asked for them), by provider, a cash view, cost by archetype, the
most frequent gate failures, and cost per 1k views once you record metrics. The figures in the table below are from
earlier, cheaper runs; the November 30 unlimited-budget runs and what they taught are in [LEAN.md](LEAN.md).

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


## Team evolution (how the crew gets better on its own)

The playbook and engineer loops above evolve *what* the crew makes and the code it runs. These loops
evolve *the team itself*. Each one is measured on run fitness, and each can be undone.

| Loop | What changes | How it is judged |
|---|---|---|
| **Lessons** (`lessons.py`) | After every run a retrospective agent reads the board, gates, critic and cold viewer. It blames the agent whose work caused each failure and writes a one-line lesson for that agent (`evolution/lessons.jsonl`). The next run shows each agent its top lessons for the story, picked by archetype and topic similarity. | Lessons shown in runs that score worse than runs without them (≥3 runs, margin 0.3) are retired. The retrospective sees the house rules (sign-on placement, sourcing, lint) and must not write a lesson against them; `lessons retire` removes one that slipped through. |
| **Craft** (`craft.py`, `agents/*.json`) | Each agent's "house craft" is versioned data: a list of rules appended to its instructions. `evolve` proposes a challenger craft for agents that are blamed again and again. | It is screened on the eval set first, then tried in real runs (champion vs challenger, as with playbooks). It is promoted or retired on fitness. |
| **Specialists** (`specialists.py`) | Mid-run, the executive producer can `propose_specialist` (a name, a purpose and instructions; tools come only from the existing allowlist, no code) and `consult_specialist`. Findings may only cite pages its tools returned, and they are merged into the research. | A specialist is kept or dropped on the fitness of the runs that used it. |
| **Tools** (`tool_builder.py`, `toolkit/`) | The producer can `request_tool`. The scout checks first; if nothing fits, the engineer writes a new file in `shorts/studio/toolkit/` that must meet the strict tool contract and pass a test. The producer then calls it with `use_tool`. | Normal engineer validation (red → green). A tool that fails its contract is not loaded. |
| **Graphics** (`graphics_builder.py`) | Missing graphics are built during the run as Python templates or HTML/GSAP web templates. A web template must pass HyperFrames lint and a real render (`web_render.check`), or it is reverted. | Every template is written back to the skills library with its pitfalls, so the next story reuses it. |
| **Dependencies** (`adopt.py`) | New open-source packages are adopted without a human. | See below. |

### Build only what does not exist: the capability scout

Before anything is built, `capability.py` climbs a ladder and records its choice in
`evolution/decisions/<name>.md`, which the engineer then works from:

1. **reuse**: a skill in `shorts/skills/` (word overlap with the need) already does it. Its advice is
   passed to the director, and nothing is built.
2. **adapt_block**: a HyperFrames registry block (`hyperframes catalog`) is close. Its source is fetched
   and handed to the engineer.
3. **adopt_package**: a PyPI or npm package does the hard part. The package is looked up, vetted and adopted.
4. **build_python / build_web**: write it, in the right lane. Use JS (GSAP, d3) for animated charts and maps.
5. **decline**: not worth building for this story.

### Safe adoption of open-source packages

`adopt.adopt(ecosystem, name)` runs these steps in order and journals the result
(`evolution/adoptions.jsonl`):
1. Vet the metadata: the license must be on the allowlist (copyleft is rejected), the latest release
   must be less than `max_age_days` old, and the package must be under `max_size_mb`.
2. Run `pip-audit` or `npm audit` when available.
3. Install into a sandbox (`pip --no-deps --target`, `npm --ignore-scripts`) and run an import test.
4. Pin the package: Python packages go to `requirements-evolved.txt`; npm packages are saved with
   `--save-exact` in `shorts/graphics/web`.

`adopt rollback` uninstalls the package and removes its pin.

### Skills library

`shorts/skills/<name>/SKILL.md` has one recipe per capability. Its frontmatter holds kind, lane, code,
use_when and inputs. Its body holds "When to use" and "Pitfalls (learned)". The director's catalogue,
the producer's context and the scout all read it. New builds add a recipe; existing recipes are never
overwritten. Run memory records `graphics_used`, so `skills.usage()` can show which skills go with good runs.

### Eval set: test a change before a real run pays for it

With `eval.autofreeze`, every judged run is frozen to `evolution/eval/cases/<run_id>.json`: the
brief, the dossier, the viewer questions and the playbook (up to `max_cases`). `eval` replays the cases
with the challenger and with the champion. It runs the treatment (for the story editor), the write,
the critic and the cold viewer, with lessons off and every other agent pinned to its champion.

Each arm is scored as `0.5·critic/10 + 0.3·understood + 0.2·worth_following`. If the challenger's mean
is lower than the champion's mean minus `max_regression`×0.1, that is a regression. `evolve` screens new
challengers on `on_propose` cases and retires regressions before they reach a real run. Set
`required_for_promotion` to also block promotion without a passing eval. The critic and the cold
viewer are not evaluated this way, because they are the judges.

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
- `platforms`, `target_platforms`, `duration_headroom_s` (advisory upload-window note only; never limits length)
- paths: `runs_dir` (default `runs`), `memory` (`runs/memory.jsonl`), `evolution_dir`
- `code_evolution`: engineer boundaries, sandbox contents, test command and limits (defaults in
  `shorts/studio/engineer.py`)
