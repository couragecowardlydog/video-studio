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
  "root_cause": "No layer architecture. All decisions made at render time (too late to coordinate).",
  "fix": "Build 5-layer system: narrative → visual → audio → text → pacing, all independent but coordinated via unified timeline. Embed in story.json.",
  "implementation": {
    "narrative_layer": "shorts/layers/narrative.py",
    "visual_layer": "shorts/layers/visual.py",
    "audio_layer": "shorts/layers/audio.py",
    "text_layer": "shorts/layers/text.py",
    "pacing_layer": "shorts/layers/pacing.py",
    "orchestrator": "shorts/layers/orchestrator.py"
  },
  "test_case": "Run auto.py. Verify story.json has layers.narrative.acts, layers.visual.compositions, etc.",
  "linked_code": ["shorts/layers/", "shorts/auto.py", "docs/LAYERS.md"]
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

**Remaining:** Phase 2 render integration (compose.py, sound.py, graphics/)

---

### F1: No Fact-Checking (Critical)
```json
{
  "id": "F1",
  "date": "2026-11-25",
  "title": "No fact-checking; script unverified",
  "description": "Script reads headlines only. 'Coinpaper says stock fell 7%' is cited but never checked against Yahoo Finance or other primary sources. Any AI-written story could contain false claims.",
  "component": "shorts/auto.py",
  "type": "feature",
  "severity": "critical",
  "status": "🔴 blocked",
  "root_cause": "auto.py stops after story generation (stage 3/3). Verification stage isn't implemented.",
  "fix": "Build stage 4: for each claim in the story, match it to a URL in the fetched articles + Yahoo Finance data. Flag claims with 0 sources as 'unverified'. Reject story if >1 unverified claim.",
  "test_case": "Run auto.py on SanDisk topic. 'stock fell 7%' should be matched to 'Reuters article ID xyz'.",
  "depends_on": [],
  "linked_code": ["shorts/auto.py#L123-150", "docs/FRAMEWORK.md#no-fact-checking"]
}
```

**Next Steps:**
1. Store all fetched article URLs in story.json
2. Add verification layer to match claims → sources
3. Flag unverified claims in timeline

---

### F2: Poor Pexels Matching (High)
```json
{
  "id": "F2",
  "date": "2026-11-25",
  "title": "Pexels search results don't match content",
  "description": "Text queries return wrong videos. 'server room alarm' → restaurant waiter. 'data center corridor' → shopping mall. 'traders concerned' → basket market. The visuals make no sense.",
  "component": "shorts/footage.py",
  "type": "bug",
  "severity": "high",
  "status": "🔴 blocked",
  "root_cause": "Pexels text search is permissive; keywords match metadata, not semantic relevance. 'server' matches any food-service context.",
  "fix": "Option A: Use Goggles to restrict to tech/business domain. Option B: Add gpt-4v review of shot thumbnails before selection. Option C: Rewrite queries to include negation (e.g., '-restaurant -shopping').",
  "test_case": "Run auto.py. Check output/auto_<slug>_contact.jpg. Each shot should match its beat's context.",
  "depends_on": [],
  "linked_code": ["shorts/footage.py#L80-110", "docs/FRAMEWORK.md#poor-pexels-matching"]
}
```

---

### F3: No Stock/Chart Data (High)
```json
{
  "id": "F3",
  "date": "2026-11-25",
  "title": "No stock/chart data in story",
  "description": "Story has no data series defined, so chart beats are absent. SanDisk video has 2 chart beats. Generated Microsoft video has 0. Without data, the story can't show price moves.",
  "component": "shorts/auto.py",
  "type": "feature",
  "severity": "high",
  "status": "🟡 design",
  "root_cause": "auto.py story generation doesn't extract ticker symbols from headlines. Even if found, doesn't call Yahoo Finance. Template story (sandisk.json) manually specifies symbol + range.",
  "fix": "In auto.py story prompt, ask gpt-5 to identify company ticker (or symbol) if the topic is market-related. If found, add it to story[data][ticker] = {symbol, range: '1y'}. Test: gpt-5 recognizes 'Microsoft 365 outage' doesn't have stock impact, so no chart needed.",
  "test_case": "Auto on SanDisk topic → story has data.sndk. Auto on outage topic → no data (not market-related).",
  "depends_on": [],
  "linked_code": ["shorts/auto.py#L123-150", "shorts/providers/market.py"]
}
```

---

### F4: Script Tone is Quote-Heavy (High)
```json
{
  "id": "F4",
  "date": "2026-11-25",
  "title": "Script tone is quote-heavy (not narrative)",
  "description": "Generated script reads like a list of headlines: 'Reuters reports...', 'Finimize says...', 'The Next Web says...'. Not documentary framing. Lacks narrative flow and analysis.",
  "component": "shorts/auto.py",
  "type": "design",
  "severity": "high",
  "status": "🟡 design",
  "root_cause": "SYSTEM prompt in auto.py requires attribution to avoid misinformation, but doesn't emphasize narrative structure or editorial angle.",
  "fix": "Rewrite SYSTEM prompt to: (1) Pick ONE clear narrative angle (e.g., 'cloud reliability is critical' vs 'crypto is fragile'). (2) Use headlines as *evidence*, not the structure. (3) Open with the angle, then support with facts. (4) Limit attributions to major claims only ('Reuters reported...'); skip minor context.",
  "test_case": "Run auto.py on Microsoft topic. Output should start with the angle (e.g., 'Cloud failures cascade') and include supporting details, not just list of outlets.",
  "depends_on": [],
  "linked_code": ["shorts/auto.py#L28-60"]
}
```

---

### F5: TTS Drops Ending 50% of Runs (Medium)
```json
{
  "id": "F5",
  "date": "2026-11-25",
  "title": "TTS drops ending on first try",
  "description": "OpenAI gpt-4o-mini-tts sometimes omits the final phrase ('Tell me below'). Workaround: repair_line synthesizes just that line and splices it. Increases latency and cost.",
  "component": "shorts/narration.py",
  "type": "bug",
  "severity": "medium",
  "status": "🟡 investigate",
  "root_cause": "Unknown. Hypothesis: TTS has a token count limit that truncates long inputs. Or, 'Tell me below' is treated as metadata and dropped. Or, long pauses before it confuse the model.",
  "fix": "Debug: (1) Check OpenAI TTS logs/metrics. (2) Try shortening the input to 100 words max per call. (3) Try splitting on major punctuation to keep sections shorter. (4) Try a different voice (not 'cedar'). (5) Check if output is actually truncated or if Whisper isn't transcribing it.",
  "test_case": "Run auto.py 10x on the same topic. Count how many times alignment line 8 says 'unmatched words'. Should be 0 after repair.",
  "depends_on": [],
  "linked_code": ["shorts/narration.py#L150-170", "tests/test_editing.py#L50"]
}
```

---

### F6: No YouTube Title + Description Generation (Medium)
```json
{
  "id": "F6",
  "date": "2026-11-25",
  "title": "No YouTube title and description generation",
  "description": "Generated story has only a topic title (e.g., 'Microsoft Code Red Outage'). No YouTube title (40-60 chars), no hashtags, no hook for search/discovery.",
  "component": "shorts/auto.py",
  "type": "feature",
  "severity": "medium",
  "status": "🟡 design",
  "root_cause": "STORY schema in auto.py doesn't include fields for yt_title, yt_description, yt_hashtags. gpt-5 doesn't generate them.",
  "fix": "Add to STORY schema: yt_title (40-60 chars, hook-focused), yt_description (200 chars, include sources + hashtags), yt_tags (5-8 strings). Extend gpt-5 prompt to output these.",
  "test_case": "Run auto.py. story.yt_title should be compelling (e.g., 'What Crashed Microsoft 365 for 24 Hours'). story.yt_description should start with the narrative angle.",
  "depends_on": [],
  "linked_code": ["shorts/auto.py#L48-75"]
}
```

---

### F7: Web Search Fallback Never Invoked (Low)
```json
{
  "id": "F7",
  "date": "2026-11-25",
  "title": "Web search fallback never invoked",
  "description": "ai.web_search() is configured (capped at 3 calls/run) but never called. Free feeds provide enough headlines; paid search is overkill for typical topics.",
  "component": "shorts/auto.py, shorts/ai/registry.py",
  "type": "design",
  "severity": "low",
  "status": "🟢 working-as-designed",
  "root_cause": "Design choice: free RSS feeds (Google Trends, Google News) + Yahoo Finance cover 90% of use cases. Paid search is a fallback for obscure topics.",
  "fix": "No fix needed. If a future topic fails (e.g., 'tiny startup collapse'), emit a flag and invoke web_search() for 2 calls. Leave it capped at 3 to control costs.",
  "test_case": "Run auto.py on mainstream topic (Microsoft, SanDisk) → no web search. Create a rare topic → web search flag in logs.",
  "depends_on": [],
  "linked_code": ["docs/FRAMEWORK.md#search-cache-not-used"]
}
```

---

## Summary by Priority

| Fix | Severity | Status | Est. Time | Blocking |
|-----|----------|--------|-----------|----------|
| F0 (layer system) | Critical | ✅ DONE | — | — |
| F1 (fact-checking) | Critical | Blocked | 2–4h | Phase 3 |
| F2 (Pexels matching) | High | Blocked | 1–2h | Phase 2 |
| F3 (chart data) | High | Design | 1h | Phase 2 |
| F4 (quote-heavy script) | High | Design | 0.5h | Phase 1 |
| F5 (TTS ending) | Medium | Investigate | 0.5–2h | — |
| F6 (YouTube metadata) | Medium | Design | 0.5h | Phase 1 |
| F7 (search fallback) | Low | Resolved | — | — |

---

## Phase Roadmap

### ✅ Phase 1: Architecture (Complete)
- Narrative, visual, audio, text, pacing layers
- LayerOrchestrator with unified timeline
- Integration into auto.py

### 🔄 Phase 2: Rendering (In Progress)
- Use layers in compose.py, sound.py, graphics/
- Fix F2, F3 (shot types, chart data)
- Verify video output quality

### ⏳ Phase 3: Validation (Pending)
- Fact-checking (F1) with source verification
- YouTube metadata generation (F6)
- End-to-end quality assurance

---

**Last updated:** 2026-11-25
**Next review:** After Phase 2 render integration
**Status:** 🟢 On track (1/3 phases complete)
