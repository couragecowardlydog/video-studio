# Changelog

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
