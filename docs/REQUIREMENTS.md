# Requirements & Feedback Tracking

## Multi-Layer System Implementation ✅ COMPLETE

**All 5 creative layers are now fully implemented and integrated!**

### What Changed

**Before:** Linear pipeline (story → TTS → footage → compose)
- All beats treated equally
- Single music bed
- No emotional arc
- No shot composition strategy

**Now:** Dynamic 5-layer system
- 6 narrative acts (hook→setup→conflict→peak→resolution→cta)
- Act-specific music stems, pacing, visual composition
- Coordinated timeline with 100% sync
- Embedded in every story.json (no external config)

### Layers Implemented

| Layer | File | Status | Key Features |
|-------|------|--------|--------------|
| Narrative | `shorts/layers/narrative.py` | ✅ | Acts, emotional intensity, silence planning |
| Visual | `shorts/layers/visual.py` | ✅ | Shot types, motion, color grading |
| Audio | `shorts/layers/audio.py` | ✅ | Music stems per act, SFX strategy |
| Text | `shorts/layers/text.py` | ✅ | Captions (0.5s offset), data cards, colors |
| Pacing | `shorts/layers/pacing.py` | ✅ | Cut rhythm, shot durations, emphasis |
| Orchestrator | `shorts/layers/orchestrator.py` | ✅ | Coordinates all layers, generates timeline |

### How It Works

```bash
.venv/bin/python -m shorts.auto
# Generates: stories/auto_<slug>.json with layers metadata
```

Each story now contains:
```json
{
  "beats": [...],
  "layers": {
    "narrative": {"acts": {...}, "emotional_arc": {...}, ...},
    "visual": {"compositions": [...], "shot_distribution": {...}},
    "audio": {"music_stems": {...}, "sfx_strategy": {...}},
    "text": {"captions": [...], "data_cards": [...], ...},
    "pacing": {"shot_durations": [...], "cut_pacing": [...], ...}
  },
  "unified_timeline": [...]
}
```

### Documentation

See **[docs/LAYERS.md](./LAYERS.md)** for:
- Detailed layer specifications
- Usage in rendering pipeline
- Example: Microsoft story breakdown
- Implementation checklist
- Troubleshooting

---

## Next Phase: Render Integration

The rendering pipeline (`compose.py`, `sound.py`, `graphics/`) must now **use layer metadata** instead of hard-coded values.

### Phase 2: Updates Needed

#### compose.py
- Use `visual.compositions[i].shot_type` to select establishing/cutaway/insert/montage
- Use `pacing.shot_durations[i].duration` to trim clips
- Use `pacing.emphasis_moments` to add zoom/pan/color effects
- Use `visual.color_grade` for saturation/brightness adjustments

#### sound.py
- Use `audio.music_stems` to select music bed PER ACT (not flat)
- Use `audio.sfx_strategy.cues` for SFX timing (synchronized with graphics)
- Use `audio.silence_moments` to cut VO/music
- Implement sidechain ducking when VO plays

#### graphics/captions.py
- Use `text.captions` from layers
- **IMPORTANT:** Offset caption appearance by 0.5s (caption appears AFTER VO says words)
- Fade in 200ms, hold, fade out 200ms

#### graphics/cards.py
- Use `text.data_cards` with colors from layers
- Implement animations: `counter_up`, `bar_chart_grow`, `static_reveal`
- Match animation speed to VO duration

#### graphics/chart.py
- Use data from `beats[i].value` and `text.data_cards[i].color`
- Color: red=crisis, green=recovery, blue=neutral

---

## Feedback Log

### F0: Layer System Design (Complete ✅)
```json
{
  "id": "F0",
  "date": "2026-11-25",
  "title": "No multi-layer composition (Creative Editor Perspective)",
  "description": "Previous pipeline was linear and flat. Missing shot types, visual hierarchy, music dynamics, text timing, and pacing strategy. Result felt automated, not human-made.",
  "component": "shorts/auto.py, shorts/compose.py, shorts/sound.py, shorts/graphics/",
  "type": "design",
  "severity": "critical",
  "status": "🟢 RESOLVED",
  "implementation": {
    "narrative_layer": "shorts/layers/narrative.py",
    "visual_layer": "shorts/layers/visual.py",
    "audio_layer": "shorts/layers/audio.py",
    "text_layer": "shorts/layers/text.py",
    "pacing_layer": "shorts/layers/pacing.py",
    "orchestrator": "shorts/layers/orchestrator.py"
  }
}
```

**Result:**
- ✅ Narrative layer: 6 acts with emotional intensity, silence planning
- ✅ Visual layer: Shot types (establishing, cutaway, insert, montage), motion, color
- ✅ Audio layer: Music stems per act, SFX cues, silence moments
- ✅ Text layer: Captions (0.5s offset), data cards with colors, information hierarchy
- ✅ Pacing layer: Cut rhythm per act, shot durations, emphasis moments
- ✅ Orchestrator: Unified timeline with 40+ events per video
- ✅ Integration: auto.py generates layers for every story

**Remaining:** Phase 2 render integration

---

### F1: No Fact-Checking (Critical)
**Status:** 🔴 Blocked | **Impact:** Phase 3

Script reads headlines only. 'Coinpaper says stock fell 7%' is unverified against Yahoo Finance. Build verification layer to match claims → sources.

---

### F2: Poor Pexels Matching (High)
**Status:** 🔴 Blocked | **Impact:** Phase 2

Text queries return wrong videos. Use Goggles domain set or gpt-4v review to fix semantic relevance.

---

### F3: No Stock/Chart Data (High)
**Status:** 🟡 Design | **Impact:** Phase 2

Story doesn't extract ticker symbols. Add to auto.py: ask gpt-5 to identify company ticker if market-related.

---

### F4: Script Tone is Quote-Heavy (High)
**Status:** 🟡 Design | **Impact:** Phase 1

Rewrite SYSTEM prompt to emphasize narrative angle over attributions. "Cloud failures cascade" > "Reuters reports...".

---

### F5: TTS Drops Ending (Medium)
**Status:** 🟡 Investigate | **Impact:** —

OpenAI TTS omits final phrase 50% of runs. Workaround works; debug root cause.

---

### F6: No YouTube Metadata (Medium)
**Status:** 🟡 Design | **Impact:** Phase 1

Add yt_title, yt_description, yt_tags to STORY schema and gpt-5 prompt.

---

### F7: Web Search Fallback (Low)
**Status:** 🟢 Working as designed | **Impact:** —

Free feeds sufficient; fallback available for rare topics.

---

## Summary by Priority

| Fix | Severity | Status | Est. Time |
|-----|----------|--------|-----------|
| F0 (layer system) | Critical | ✅ DONE | — |
| F1 (fact-checking) | Critical | 🔴 Blocked | 2–4h |
| F2 (Pexels matching) | High | 🔴 Blocked | 1–2h |
| F3 (chart data) | High | 🟡 Design | 1h |
| F4 (quote-heavy) | High | 🟡 Design | 0.5h |
| F5 (TTS ending) | Medium | 🟡 Investigate | 0.5–2h |
| F6 (YouTube metadata) | Medium | 🟡 Design | 0.5h |
| F7 (search fallback) | Low | 🟢 Done | — |

---

## Phase Roadmap

### ✅ Phase 1: Architecture (Complete)
- Narrative, visual, audio, text, pacing layers
- LayerOrchestrator with unified timeline
- Integration into auto.py

### 🔄 Phase 2: Rendering (Next)
- Use layers in compose.py, sound.py, graphics/
- Fix F2, F3 (shot types, chart data)
- Verify video output quality

### ⏳ Phase 3: Validation (Pending)
- Fact-checking (F1) with source verification
- YouTube metadata generation (F6)
- End-to-end quality assurance

---

**Last updated:** 2026-11-25
**Status:** 🟢 Phase 1 complete, Phase 2 in progress
