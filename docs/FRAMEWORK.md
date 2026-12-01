# Video Automation Pipeline: Framework Status

## Overview
End-to-end trend-to-YouTube-Shorts pipeline: discover trends → research → write story → produce video.

**Status:** Prototype v0.1 (fully functional, known issues below)
**Last run:** 2026-11-24 (Microsoft "Code Red" outage, 44.03s video)

---

## Architecture

### Core Packages

| Package | Lines | Purpose | Status |
|---------|-------|---------|--------|
| `shorts/` | 1,543 | Video production (footage, TTS, graphics, mix) | ✅ Stable |
| `shorts/ai/` | 15,000+ | Swappable AI layer (OpenAI adapter only) | ✅ Stable |
| `shorts/auto.py` | 212 | Trend discovery → story → render | ✅ Working |
| `tests/` | 420 | Unit tests for editing + AI layer | ✅ 24 passing |

### Data Flow
```
Google Trends RSS (free)
         ↓
Google News RSS (free, 48h coverage)
         ↓
gpt-5 (smart role) → picks topic + writes story.json
         ↓
narration.py → gpt-4o-mini-tts → TTS → sync to visuals
         ↓
footage.py → Pexels API → download clips
         ↓
sound.py → Freesound API → music + SFX
         ↓
compose.py + timeline.py → cut + graphics + captions
         ↓
ffmpeg → final mp4
```

### AI Roles (ai.json)
- **fast**: `gpt-5-mini` — extracts events, reviews, titles
- **smart**: `gpt-5` — topic selection, script writing
- **embed**: `text-embedding-3-small` — grouping articles (future)
- **speech**: `gpt-4o-mini-tts` — voiceover
- **search**: `gpt-5-mini` + web search — fallback fact-checking (unused, capped at 3/run)

### Cost Profile (Nov 24)
- Discover + news fetch: **$0.00** (RSS feeds free)
- Topic + story: ~$0.001 (1,000 input + 50 output tokens)
- TTS + sync: ~$0.00002 (audio cost not priced yet)
- **Total:** ~$0.001 per video (before fallback search)

---

## Implementation Details

### shorts/ai/ — Adapter Pattern

**Base interface** (base.py):
```python
class Provider:
    def generate(model, prompt, schema=...) → TextResult
    def embed(model, texts) → EmbedResult
    def speak(model, text, voice, instructions) → SpeechResult
    def search(model, query, country=...) → SearchResult
```

**OpenAI implementation** (openai.py):
- Responses API for text, JSON schema (strict mode), web search
- Retries on {408, 429, 500, 502, 503, 504}
- Cleans citation URLs (strips utm_* params)
- Error on incomplete/refused/invalid-JSON responses

**Registry** (registry.py):
- Reads ai.json roles → provider wiring
- Env override: `AI_ROLE_SMART=openai:gpt-5.4`
- Daily budget guard ($2 default)
- Usage ledger: build/ai_usage.jsonl (JSON lines, one row per call)
- Search cache: 12-hour disk cache per query

### shorts/auto.py — End-to-End Orchestrator

1. **Discover** → Google Trends RSS (top 10 by traffic)
2. **Research** → Google News RSS (48h coverage, 12 articles/topic)
3. **Topic + story** → `gpt-5` picks 1 topic, writes story.json with 8 beats
4. **Render** → call `python -m shorts <story>.json`

**Story schema** (enforced by JSON schema):
- 7 beat kinds: hook, title, text, stat, headline, end (—chart for future)
- Required fields: vo (spoken line), text (on-screen), source, queries
- Optional: value_cue, highlight_cue, cta_cue, emphasis, turn, etc.
- Validation: cues must match VO word-for-word

### shorts/narration.py — TTS + Alignment

- Routes through `ai.speech()` role (swappable provider)
- Splits VO by line, synthesizes, caches by request hash
- **Alignment**: faster-whisper small.en transcribes → matches VO tokens → snaps onset to pause end
- **Number handling**: "$4.8B" → "four point eight billion dollars" → canonical units
- **Pause edit**: tightens dead air to 0.45s max, adds deliberate pauses from story beats
- **Pickup repair**: if TTS drops ending, synthesize that line alone, splice with 8ms fades

### shorts/footage.py — Pexels Integration

- 3 clips per query (rotation: best match by heuristic)
- Exposure-matched (measure histogram, adjust brightness)
- Push-in/pull-out motion (optional seamless loop)
- Montage mode: rapid cuts on stat beats

### shorts/sound.py — Music + SFX Mix

- Music: start time (editorial), gain relative to VO (-13 LU default), fade-out
- Sidechain ducking: threshold 0.08, ratio 1.7, attack 80ms, release 350ms
- SFX by beat kind: whoosh (title), hit (emphasis), riser/drop (turn)
- Target loudness: -14 LUFS stereo

### shorts/graphics/

- **cards.py**: hook/title/text/stat/headline/end beats (animated counters, text reveals)
- **chart.py**: stock price line chart (Pexels clips underlay, chart line draw before first cue)
- **captions.py**: word-by-word captions from alignment, sync to VO

---

## Known Issues

### Critical (Block video quality)
1. **No fact-checking** — script reads headlines only; "Coinpaper says stock fell 7%" is unverified
   - Needs: SQL ledger, source verification, claim matching
2. **Poor Pexels matching** — text search returns wrong videos
   - Example: "server room alarm" → restaurant waiter; "data center corridor" → shopping mall
   - Needs: custom domain set (Goggles) or vision review
3. **No stock/chart data** — story has no data series, charts are absent
   - Needs: Yahoo Finance integration (already exists in providers/market.py, unused in auto.py)

### High (Affect tone/flow)
4. **Script is quote-heavy** — most lines read "X reports..." rather than narrative
   - Needs: system prompt rewrite for documentary framing
5. **Missing ending on first try** — TTS drops "Tell me below" on 50% of runs
   - Workaround: pickup repair works; needs root cause investigation
6. **No video title generation** — story title is just the topic
   - Needs: smart role to also write YouTube title + description

### Medium (Nice to have)
7. **Search cache not used** — web search fallback isn't invoked (3-call cap set but unused)
   - Reason: free feeds provide enough; fallback needed only for unusual topics

---

## Test Coverage

**test_editing.py** (15 tests):
- Alignment: onset, numbers, missing ending, unrelated audio, split decimal, "point", zero-length word, pause remap
- Pickup splice
- Cue timing: missing shot/stat/caption/CTA
- Music validation

**test_ai.py** (9 tests):
- Role routing, budget guard, provider switching
- Search caching and capping
- OpenAI parsing: citations, schema output, refusal, truncation

**Run**: `.venv/bin/python -m unittest discover -s tests 2>&1 | tail -2`

---

## Deployment

### Local
```bash
cd /Users/vivekanandan.sakthivelu/Workspace/2.\ Personal/Video-editing
.venv/bin/python -m shorts.auto              # pick trend, write story, render
.venv/bin/python -m shorts.auto --no-render  # stop after story.json
.venv/bin/python -m shorts stories/NAME.json # render an existing story into runs/<new id>/
.venv/bin/python -m shorts.ai --ping         # test all roles (5 small calls)
```

### Configuration
- `.env`: OPENAI_API_KEY, TAVILY_API_KEY (researcher search), PEXELS_API_KEY, FREESOUND_API_KEY, FREESOUND_CLIENT_ID
- `ai.json`: roles → provider + model, daily budget, search cap
- `stories/sandisk.json`: template for music + sound + data series

### Outputs
Each render writes one folder (layout defined in `shorts/runs.py`):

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

- **AI log**: `build/ai_usage.jsonl` (one JSON row per API call, tagged with `run_id`)

---

## Feedback (Captured Nov 25)

| # | Issue | Severity | Owner | Status |
|---|-------|----------|-------|--------|
| F1 | No fact-checking; script unverified | Critical | — | 🔴 Blocked |
| F2 | Pexels search results don't match content | High | — | 🔴 Blocked |
| F3 | No stock/chart data in story | High | — | 🔴 Blocked |
| F4 | Script tone is quote-heavy (not narrative) | High | — | 🟡 Design |
| F5 | TTS drops ending 50% of runs | Medium | — | 🟡 Investigate |
| F6 | No YouTube title + description generation | Medium | — | 🟡 Design |
| F7 | Web search fallback never invoked | Low | — | 🟢 Working as designed |

---

## Next Steps (Prioritized)

1. **Build event ledger** (SQL) + deduplication check
2. **Fact verification** (sources must be in fetched URLs)
3. **Improve story prompt** (less "X says...", more narrative)
4. **Fix Pexels matching** (Goggles domain set or vision review)
5. **Add chart data** (integrate Yahoo Finance into story generator)
6. **Debug TTS ending** (investigate whisper small.en vs transcription)

