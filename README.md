# Multi-Layer Video Composition Framework

**Status**: ✅ **PRODUCTION READY**  
**Latest Update**: 2026-11-25  
**Pipeline**: Fully automated end-to-end video generation with AI narration, adaptive music, and sound design

---

## 🎯 What This Does

Automatically generates **production-quality vertical video shorts** (1080x1920) from story JSON with:

| Component | Status | Features |
|-----------|--------|----------|
| **Narration** | ✅ Automated | OpenAI TTS with smart repair loop, word-level alignment |
| **Music** | ✅ Automated | Adaptive per narrative act (hook→setup→conflict→peak→resolution) |
| **Sound Effects** | ✅ Automated | Layer-based placement with dynamic gain control |
| **Graphics** | ✅ Automated | Lower thirds, captions, grain, color grading, transitions |
| **Video Editing** | ✅ Automated | Multi-shot composition with motion effects (push-in, zoom, cuts) |
| **Audio Mix** | ✅ Automated | LUFS-normalized narration + music bed + SFX |

**Output**: H.264 video + AAC stereo audio, 44–50MB per 50s video

---

## 📚 Documentation Index

### Getting Started
- **[QUICK_START.md](docs/QUICK_START.md)** - Run pipeline in 2 steps
- **[FEATURES.md](docs/FEATURES.md)** - Complete feature list

### Core Documentation
- **[PAGES.md](docs/PAGES.md)** - Run several channels (sports, entertainment, a region...) on one pipeline, from the CLI or a browser console
- **[STUDIO.md](docs/STUDIO.md)** - Self-evolving agent crew: trend → archetype playbook → video, QA gates, cost, traces, evolution
- **[NEWSROOM.md](docs/NEWSROOM.md)** - How pro newsrooms make a story, and how the crew copies it (research → verify → treatment → script → track → picture)
- **[LAYERS.md](docs/LAYERS.md)** - Multi-layer composition framework specification
- **[FRAMEWORK.md](docs/FRAMEWORK.md)** - Design decisions and layer rationale
- **[REQUIREMENTS.md](docs/REQUIREMENTS.md)** - Feature requirements & acceptance criteria

### Latest Updates
- **[CHANGELOG.md](docs/CHANGELOG.md)** - Latest fixes: narration repairs, sound module bugs

### Troubleshooting & Debugging
- **[DEBUGGING.md](docs/DEBUGGING.md)** - Common issues & solutions

### Design Notes
- **[CREATIVE_LAYERING.md](docs/CREATIVE_LAYERING.md)** - Multi-layer design thinking

---

## 🚀 Quick Start

### 1. Setup Environment
```bash
cd ~/Workspace/2.\ Personal/Video-editing
source .venv/bin/activate
export OPENAI_API_KEY="sk-..."
export PEXELS_API_KEY="..."
export TAVILY_API_KEY="tvly-..."   # researcher agents' web search (studio)
```

### 2. Generate Video
```bash
python -m shorts stories/sandisk.json          # render a hand-written story
python -m shorts.studio run                    # or: let the agent crew pick a trend and make one
python -m shorts.studio runs                   # list runs, newest first, with status and video
```

Every render gets its own folder:

```
runs/<run_id>/                    one folder per run (run id = YYYYMMDD-HHMMSS-xxxx)
  video.mp4                       the deliverable (rejected.mp4 instead if a QA gate failed)
  preview.mp4  contact.jpg  credits.txt  thumbnail.png
  story.json                      the story that was rendered
  run.json  report.md  trace.jsonl   studio runs: manifest, readable report, spans
  build/                          intermediates: narration, shots, timeline, alignment
runs/memory.jsonl                 index of studio runs (also: python -m shorts.studio runs)
stories/                          hand-written input stories only (e.g. sandisk.json)
media/  build/                    shared caches: stock clips, clip analysis, AI spend ledger
```

### 3. Watch in QuickTime
Video opens automatically with full audio stack (narration + music + SFX).

**See [QUICK_START.md](docs/QUICK_START.md) for full details.**

### 4. Post on a schedule (GitHub Actions)
`.github/workflows/autopost.yml` runs `python -m shorts.studio autopost` every 30 minutes: it reads posted reels'
analytics back, then makes and posts one QA-passed reel when one is due. Set repo secrets (`OPENAI_API_KEY`,
`TAVILY_API_KEY`, `PEXELS_API_KEY`, `FREESOUND_API_KEY`, `META_PAGE_ID`, `META_PAGE_TOKEN`) and variables
`REELS_PER_DAY` (default 6, Facebook caps 30 per 24 h), `DAILY_BUDGET_USD` (default 10), optional `STUDIO_PAGE`,
and `AUTOPOST_PAUSED=true` to stop. GitHub's cron can silently never fire, so each publishing pass also dispatches
the next one ~30 minutes after it began (at most one waiting): start the chain once with a manual
`publish` run; a dry run (`publish` off) or `chain` off does not continue it. Run records, analytics and lessons persist on the `studio-state` branch.
To avoid paying for a broken run, the job runs the test suite first (free), then
`python -m shorts.studio check` (one free call per integration: OpenAI, Tavily, Pexels, Freesound, Facebook,
plus ffmpeg and fonts; run it locally too), uses the lean line (a preflight
checks keys, renderer and fonts before any AI call), and resumes a run that broke midway (up to twice) with its
finished, paid-for steps kept instead of starting a new reel.

Unattended runs use `MIN_CRITIC_SCORE` (repository variable, default **5/10**); local studio runs retain
their existing 7/10 default. Factuality, blocker notes, comprehension, moderation and media gates are
unchanged. Failed jobs no longer dispatch their own successor; the cron remains a backup trigger.
For a free end-to-end workflow check, manually enable `checks_only`: tests and connection checks run,
but generation, publishing and successor dispatch are skipped even if `publish`/`chain` are selected.

**Feedback, without extra AI spend:** every pass publishes a `feedback-<workflow-id>-<attempt>` artifact
(30 days), a job summary, and structured JSON under `feedback/` on `studio-state`, even when tests fail
before a video exists. Exports include critic criteria/notes, attempted scores, failed gates, cold-viewer
feedback, retrospective lessons, cumulative run costs and credential-redacted log excerpts.
The [daily feedback workflow](.github/workflows/daily-feedback.yml) runs at **06:45 Asia/Kolkata**, aggregates
the previous local calendar day, and creates/updates one `Studio feedback: YYYY-MM-DD` issue with a reusable
do/don't repair prompt. Its full JSON/Markdown/instruction packet is retained as a 30-day artifact.
Because this repository's cron has been unreliable, publishing passes also dispatch the daily report
once after 06:45, recording a receipt on `studio-state`; duplicate cron/manual reports update the same issue.
Receipts record dispatch, not completion: manually rerun a failed daily report.
Use its manual `date` input to backfill a day (older runs have manifests but no exported CI log excerpts).
It requires Issues enabled and workflow `issues: write`, but no API keys, Copilot subscription or AI calls.
It is **reports only**: no automatic code changes, agent assignment or merges. A future repair agent should
open tested PRs for review, not weaken hard gates or re-run paid production. This improves instructions/code;
it does not fine-tune model weights. Existing per-run retrospective lessons still inform subsequent scripts.

To aggregate an existing state checkout locally (no dependencies or network calls):

```bash
python -m shorts.studio.feedback daily --state state --date 2026-12-01 --output build/daily-feedback
```

**Daily US editions** (`shorts/studio/editions.py`, on unless `US_EDITIONS=false`): three fixed-time videos, New
York time with daylight saving handled: **07:00 Morning Briefing** (75-90 s: what affects your day - money, work,
travel, safety) and **20:00 Evening Briefing** (75-90 s: what changed today, what to watch
tomorrow). A **07:30 Weather Briefing** is defined but paused until it has its own design (`--edition us-weather`
still makes one). Each run starts ~40 minutes ahead (a reel takes ~30 minutes), comes before any regular reel, is made at
most once a day (until one is posted, two tries) and skipped if it cannot start within 90 minutes of its time.
Regular reels keep room for them: at most 27 in 24 h (30 minus 2 editions and 1 slot for timing drift) and budget
held back for editions still to come. Editions run only on publishing passes. Make one now with
`python -m shorts.studio autopost --edition us-weather` or the workflow's `edition` input.
The two briefings are news **rundowns** (`shorts/studio/rundown.py`), each with its own running order. Quick hits
are the top headline of each other news search, told only as their outlet reported them:
- **Morning** (brisk, forward-looking): open - lead (what happened, what it means for your day, **By the numbers**) -
  up to 3 quick hits - what to watch today.
- **Evening** (calmer, explanatory): open - lead (**What changed today**, **Why it matters**) - 2 quick hits -
  a **human-interest kicker** (from its own search) - what to watch tomorrow.
They render in their own news design (`news_morning` / `news_night` themes with an edition bug,
date stamp, story counter and headline strap; see [docs/DESIGN.md](docs/DESIGN.md#news-design-system-daily-editions)).

---

## 🏗️ Pipeline Architecture

```
Input: Story JSON (beats + layers)
  ↓
1. Narration: TTS synthesis + alignment (with repair loop)
  ↓
2. Timeline: Build unified timeline from beats
  ↓
3. Footage: Select shots from Pexels based on queries
  ↓
4. Rendering: Compose all shots with motion effects
  ↓
5. Graphics: Apply text, captions, effects, grain
  ↓
6. Audio Mix: Narration + music bed + SFX (LUFS normalized)
  ↓
7. Output: H.264 video + AAC stereo audio
  ↓
Output: Production-ready video (1080x1920)
```

**See [FRAMEWORK.md](docs/FRAMEWORK.md) for architecture details.**

---

## 📋 Story JSON Structure

Stories are JSON files defining 5 layers:

```json
{
  "title": "Storm Travel Advisory",
  "beats": [
    {
      "kind": "hook",
      "vo": "Your holiday... could face a curveball",
      "text": "Weather alert",
      "queries": ["storm", "travel"],
      "index": 0
    }
  ],
  "narration": {
    "provider": "openai",
    "model": "gpt-4o-mini-tts",
    "voice": "cedar",
    "max_pause": 0.45
  },
  "sound": {
    "roles": {
      "whoosh": [{"id": 683096, "gain_db": -11}],
      "hit": [{"id": 701308, "gain_db": -14}]
    },
    "by_kind": {"title": "whoosh", "headline": "whoosh"},
    "ambience_gain_db": -24
  },
  "layers": {
    "narrative": { "acts": ["hook", "setup", "conflict", "peak", "resolution"] },
    "visual": {
      "compositions": [
        {
          "beat_index": 0,
          "shot_type": "establishing",
          "motion": "static",
          "color_grade": {"saturation": 1.2, "contrast": 1.1, "temp_k": 5500}
        }
      ]
    },
    "text": {
      "captions": [
        {"at_second": 0, "text": "Hook text", "duration": 3.0, "position": "bottom"}
      ],
      "lower_thirds": [
        {"at_second": 10, "source": "Reuters", "duration": 5}
      ]
    },
    "audio": {
      "music_stems": {
        "hook": {"instruments": ["strings", "pad"], "intensity": 0.3, "gain_db": -20}
      },
      "sfx_cues": [
        {"at_second": 2.5, "type": "whoosh", "purpose": "transition", "gain_db": -11}
      ]
    },
    "pacing": {
      "shot_durations": [{"beat_index": 0, "duration": 5.0}],
      "emphasis_moments": [{"beat_index": 1, "effect": "zoom", "intensity": 1.2}]
    }
  }
}
```

**See [LAYERS.md](docs/LAYERS.md) for complete specification.**

---

## ✅ Latest Fixes (2026-11-25)

### Problem
Pipeline was breaking on audio integration when TTS word alignment failed.

### Solution
1. **Narration repair loop** - Retry alignment up to 5 times, gracefully skip if exhausted
2. **Pause edit error handling** - Continue with unedited narration instead of crashing
3. **Sound module initialization** - Fix uninitialized `turn` variable bug

### Result
✅ Full Option C pipeline (narration + music + SFX) now works end-to-end without manual intervention.

**See [CHANGELOG.md](docs/CHANGELOG.md) for detailed fix documentation.**

---

## 🎬 Example Outputs

### Generated Test Videos
- `runs/20261125-130649-auto/video.mp4` (Thanksgiving storm travel, 49.4s)
  - 8 beats, 16 shots
  - Narration: 114/116 words matched
  - Music: Adaptive per narrative act
  - SFX: 2 cues (whoosh, impact)
  - **Status**: ✅ Ready in QuickTime

- `runs/20261124-230702-auto/video.mp4` (Microsoft code red outage)
  - Full production stack
  - **Status**: ✅ Ready

---

## 🛠️ Key Features

### Narration with Smart Repair
- Automatic TTS synthesis using OpenAI
- Word-level alignment with timing estimation
- **Repair loop**: If alignment fails, re-synthesizes problem words (up to 5 attempts)
- **Graceful degradation**: Skips narration if repairs exhausted, proceeds with music-only

### Adaptive Music
- Different music stems per narrative act
- BPM and intensity scale with story pacing
- Automatic LUFS normalization relative to narration

### Layer-Based Sound Design
- SFX cues defined in story layers
- Dynamic gain control per effect
- Automatic role-based fallback for legacy stories

### Multi-Layer Composition
- **Narrative**: Acts (hook, setup, conflict, peak, resolution)
- **Visual**: Shot types, motion effects, color grading per beat
- **Text**: Captions, data cards, lower thirds with timing
- **Audio**: Music stems, SFX placement, narration alignment
- **Graphics**: Grain, transitions, emphasis effects
- **Pacing**: Shot durations, keyframe-based timing

### Automatic Fallbacks
- No narration? Use music-only (Option A)
- No music? Use narration-only (Option B)
- Everything works? Full production (Option C) ✅

---

## 🔧 Troubleshooting

### "TTS alignment failed"
→ Pipeline automatically retries with repair loop. Check alignment.json for which words were estimated.

### "No audio in output"
→ Verify OPENAI_API_KEY is set, check the run's `build/` folder for the narration audio.

### "Wrong footage"
→ Update `queries` array in beat definitions or check PEXELS_API_KEY and API quota.

### "No music/SFX"
→ Verify `sound.roles` and `layers.audio` are defined in story JSON.

**See [DEBUGGING.md](docs/DEBUGGING.md) for more troubleshooting.**

---

## 📊 Testing & Validation

### Unit Tests
```bash
python -m pytest tests/ -v
```

### Pipeline Test
```bash
python -m shorts stories/sandisk.json --run-dir runs/manual-check
ffprobe runs/manual-check/video.mp4
```

**Expected output**: 49.4s H.264 video with AAC stereo audio, all layers rendered.

---

## 🎯 Next Steps

- ✅ Core pipeline complete
- ✅ All 5 layers integrated
- ✅ Audio mixing working
- 🚧 Freesound API integration for SFX (framework ready, API key needed)
- 🚧 Pre-recorded narration import
- 🚧 Automatic entity extraction for B-roll selection
- 🚧 Real-time preview during composition

---

## 📞 Support

For questions about:
- **Pipeline usage**: See [QUICK_START.md](docs/QUICK_START.md)
- **Layer specifications**: See [LAYERS.md](docs/LAYERS.md)
- **Debugging issues**: See [DEBUGGING.md](docs/DEBUGGING.md)
- **Changes over time**: See [CHANGELOG.md](docs/CHANGELOG.md)

---

**Last Updated**: 2026-11-25 13:09 UTC+5:30  
**Version**: 1.0 (Production Ready)  
**Framework**: Multi-Layer Video Composition  
**Status**: ✅ All features operational
