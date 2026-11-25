# Multi-Layer Video Composition System

## Overview

The video pipeline now generates **5 independent but coordinated layers** that work together to create professional, human-crafted video storytelling. Each layer is dynamic and reusable across any topic or story.

```
Input: beats (from story.json)
  ↓
  ├─ Layer 1: Narrative (emotional arc, acts, pacing)
  ├─ Layer 2: Visual (shot types, motion, color)
  ├─ Layer 3: Audio (music dynamics, SFX, silence)
  ├─ Layer 4: Text (captions, data cards, timing)
  └─ Layer 5: Pacing (cut rhythm, emphasis, duration)
  ↓
Output: unified timeline + creative brief
```

---

## Architecture

### Layer 1: Narrative (`shorts/layers/narrative.py`)

**Purpose:** Build emotional arc and structure story into acts.

**Input:** Beats and their kinds (hook, title, text, stat, headline, end)

**Output:** 
```json
{
  "acts": {
    "hook": {"duration_target_s": 2.5, "emotional_intensity": 0.9, "tone": "shocking"},
    "setup": {"duration_target_s": 3.5, "emotional_intensity": 0.5, "tone": "curious"},
    "conflict": {"duration_target_s": 8.0, "emotional_intensity": 0.8, "tone": "urgent"},
    "peak": {"duration_target_s": 2.0, "emotional_intensity": 1.0, "tone": "intense"},
    "resolution": {"duration_target_s": 3.0, "emotional_intensity": 0.6, "tone": "hopeful"},
    "cta": {"duration_target_s": 2.0, "emotional_intensity": 0.3, "tone": "direct"}
  },
  "beat_to_act": {0: "hook", 1: "setup", 2: "conflict", ...},
  "total_duration_target_s": 20.5,
  "emotional_arc": {"hook": 0.9, "setup": 0.5, ...},
  "silence_moments": [{"at_second": 2.0, "duration": 0.5, "reason": "hook_landing"}]
}
```

**Key Features:**
- Automatic beat classification into narrative acts
- Emotional intensity curve (0.0 to 1.0)
- Planned silence moments for emphasis
- Pacing BPM and cut frequency per act

---

### Layer 2: Visual (`shorts/layers/visual.py`)

**Purpose:** Specify shot composition, motion, montage strategy, and color grading.

**Input:** Beats, narrative metadata

**Output:**
```json
{
  "compositions": [
    {
      "beat_index": 0,
      "shot_type": "establishing",
      "motion": "push_in_2s",
      "color_grade": {"saturation": 10, "brightness": 0, "contrast": 1.15},
      "composition_hierarchy": {
        "primary": "pexels_query",
        "secondary": "pexels_query_2",
        "tertiary": "pexels_query_3"
      }
    }
  ],
  "shot_distribution": {"establishing": 2, "montage": 1, ...},
  "rhythm": {"events": [...], "total_duration": 20.5}
}
```

**Shot Types:**
- **establishing:** Wide context (2-3s), slow push-in
- **cutaway:** Specific detail (1-2s), static
- **insert:** Close-up (0.5-1.5s), zoom-in
- **motion_graphic:** Animated data (1-2.5s), animated reveal
- **montage:** Rapid cuts (2-3s total, 0.3-0.5s per clip)

**Color Grading by Act:**
- Hook/Peak: +10-15% saturation, high contrast (exciting)
- Conflict: -10% saturation (grit, serious)
- Resolution: +10% saturation, warm tone (hopeful)
- Setup/CTA: Neutral

---

### Layer 3: Audio (`shorts/layers/audio.py`)

**Purpose:** Build dynamic music stems, SFX strategy, and silence planning.

**Input:** Beats, narrative metadata

**Output:**
```json
{
  "music_stems": {
    "hook": {
      "bpm": 60,
      "instruments": ["strings", "pad"],
      "intensity": 0.3,
      "gain_db": -20
    },
    "conflict": {
      "bpm": 120,
      "instruments": ["drums", "bass", "strings"],
      "intensity": 0.9,
      "gain_db": -8
    },
    ...
  },
  "sfx_strategy": {
    "cues": [
      {"beat_index": 0, "type": "whoosh", "purpose": "transition"},
      {"beat_index": 2, "type": "impact", "purpose": "emphasize_stat"}
    ]
  },
  "silence_moments": [{"at_second": 2.0, "duration": 0.5}]
}
```

**Music Dynamics:**
- Different stems per act (not flat bed)
- Gain varies: -20 LU (sparse) to -3 LU (intense)
- Crossfade transitions between stems (500ms)

**SFX Strategy:**
- **whoosh:** Before transitions (300ms)
- **impact:** When stat/graphic appears (synchronized with visual)
- **riser:** Building tension during conflict (1.5s)
- **drop:** After peak (300ms)

**Silence:** 2-3 powerful silences placed at hook landing and peak emphasis

---

### Layer 4: Text & Graphics (`shorts/layers/text.py`)

**Purpose:** Plan captions, data cards, lower thirds, and information hierarchy.

**Input:** Beats, narrative metadata

**Output:**
```json
{
  "captions": [
    {
      "beat_index": 0,
      "at_second": 0.5,
      "text": "They hit the panic button",
      "animation": "fade_in_200ms",
      "duration": 2.5,
      "exit_animation": "fade_out_200ms"
    }
  ],
  "data_cards": [
    {
      "beat_index": 2,
      "at_second": 2.5,
      "primary": "$4.8B",
      "secondary": "In losses",
      "animation": "counter_up_2s",
      "color": "red"
    }
  ],
  "lower_thirds": [
    {
      "at_second": 0.0,
      "text": "REUTERS",
      "subtext": "Nov 24, 2026",
      "duration": 4.0
    }
  ]
}
```

**Text Timing Strategy:**
- Captions appear 0.5s AFTER VO says the words (not synchronous)
- Fade in 200ms, hold for VO duration, fade out 200ms
- Max 7 words/line, 2 lines total (legible at 1080p)
- Data cards show animation while VO says the number

**Information Hierarchy:**
- Level 1 (Primary): Big stat (48pt, center, white)
- Level 2 (Secondary): Context label (24pt, sub-center, white_80)
- Level 3 (Tertiary): Source attribution (14pt, bottom-right, gray)

---

### Layer 5: Pacing (`shorts/layers/pacing.py`)

**Purpose:** Plan cut rhythm, shot durations, and emphasis moments.

**Input:** Beats, narrative metadata, visual metadata

**Output:**
```json
{
  "shot_durations": [
    {"beat_index": 0, "act": "hook", "duration": 2.5},
    {"beat_index": 1, "act": "setup", "duration": 2.5},
    {"beat_index": 2, "act": "conflict", "duration": 1.5}
  ],
  "cut_pacing": [
    {
      "beat_index": 0,
      "tempo": "slow",
      "avg_hold_duration": 2.5,
      "motion_strategy": "slow_push_in"
    }
  ],
  "emphasis_moments": [
    {
      "beat_index": 2,
      "type": "zoom_in",
      "intensity": 0.9,
      "duration_s": 1.0
    }
  ],
  "total_video_duration_s": 44.0
}
```

**Cut Pacing by Act:**
- Hook: 1 cut, 2.5s hold (slow, grab attention)
- Setup: 1-2 cuts, 2.5s per beat (let audience orient)
- Conflict: 2-4 cuts, 1-2s per beat (faster, build energy)
- Peak: 1 cut, 2.5s hold (don't cut away, emphasize)
- Resolution: 1-2 cuts, 2.5s per beat (slow down, breathe)
- CTA: 1 static shot, 2.0s (direct eye contact effect)

**Emphasis Techniques:**
- **Zoom in:** On stats and key moments (1.0s)
- **Push-in:** On hook and establishing shots (2-3s)
- **Hold:** On peak moment (don't cut)
- **Pan:** Across static shots

---

### Orchestrator (`shorts/layers/orchestrator.py`)

**Purpose:** Coordinate all 5 layers into a unified timeline and creative brief.

**Key Methods:**
- `build_all_layers(beats)` → Runs all 5 layers, validates, merges
- `_validate_layers()` → Checks for duration/timing conflicts
- `_merge_layers(beats)` → Creates unified timeline with all events
- `_generate_creative_brief(beats)` → Human-readable brief for editors
- `save_to_story(story)` → Embeds all layer metadata into story.json

**Unified Timeline Output:**
```json
{
  "unified_timeline": [
    {"at_second": 0.0, "type": "shot", "shot_type": "establishing", "motion": "push_in_2s"},
    {"at_second": 0.5, "type": "caption", "text": "...", "animation": "fade_in_200ms"},
    {"at_second": 1.0, "type": "music_stem", "act": "hook", "instruments": ["strings"]},
    {"at_second": 2.0, "type": "silence", "duration": 0.5, "reason": "hook_landing"},
    {"at_second": 2.5, "type": "shot", "shot_type": "cutaway", ...},
    {"at_second": 2.8, "type": "data_card", "primary": "$4.8B", "animation": "counter_up"},
    ...
  ]
}
```

---

## Usage in Pipeline

### 1. Auto-Generate Stories with Layers

```bash
.venv/bin/python -m shorts.auto
# Outputs: stories/auto_<slug>.json with layers metadata
```

### 2. Access Layers in Story

```python
import json

with open("stories/auto_microsoft_code_red_outage.json") as f:
    story = json.load(f)

# Access narrative arc
narrative = story["layers"]["narrative"]
print(f"Acts: {list(narrative['acts'].keys())}")
print(f"Total duration: {narrative['total_duration_target_s']}s")

# Access visual composition
visual = story["layers"]["visual"]
print(f"Shot types: {visual['shot_distribution']}")

# Access audio design
audio = story["layers"]["audio"]
print(f"Music stems: {list(audio['music_stems'].keys())}")
print(f"SFX cues: {len(audio['sfx_strategy']['cues'])}")

# Access text timing
text = story["layers"]["text"]
print(f"Captions: {len(text['captions'])}")
print(f"Data cards: {len(text['data_cards'])}")

# Access pacing
pacing = story["layers"]["pacing"]
print(f"Total duration: {pacing['total_video_duration_s']}s")
```

### 3. Use Layers in Compose/Render Pipeline

The rendering pipeline should use layer metadata to:

**compose.py:**
- Use `visual.compositions` to select shot types and motion
- Use `text` layer for caption timing (0.5s offset from VO)
- Use `pacing.shot_durations` to trim clips
- Use `pacing.emphasis_moments` to add zoom/pan effects
- Use `visual.color_grade` to apply color correction

**sound.py:**
- Use `audio.music_stems` to select music bed per act
- Use `audio.sfx_strategy` to place SFX at correct times
- Use `audio.silence_moments` to cut VO/music
- Use pacing's `emotional_arc` to modulate music gain

**graphics/:**
- Use `text.captions` for on-screen text with 0.5s offset
- Use `text.data_cards` for stat animations and colors
- Use `text.lower_thirds` for source attribution

---

## Example: Microsoft Story

**Narrative Arc:**
- Hook (2.5s, intense): "They hit the panic button"
- Setup (3.5s, curious): "Inside Microsoft's emergency mode"
- Conflict (8.0s, urgent): Timeline of failures, impact, response
- Peak (2.0s, intense): "Billions in losses in 2 hours"
- Resolution (3.0s, hopeful): "Microsoft responds; legal implications"
- CTA (2.0s, direct): "Tell me in comments: what should they have done?"

**Visual Strategy:**
- Hook: Establishing wide shot of data center, slow push-in
- Setup: Title card with animation, cutaway to tech diagrams
- Conflict: Montage of error screens, charts, graphs (fast cuts)
- Peak: Close-up of stock price chart plummeting (hold, zoom)
- Resolution: Microsoft building, boardroom, calm tone
- CTA: Static shot with text overlay

**Audio Design:**
- Hook: Sparse strings + pad (-20 LU)
- Setup: Building (strings + piano, -15 LU)
- Conflict: Intense (drums + bass, -8 LU)
- Peak: Climactic (full mix + swell, -3 LU)
- Resolution: Calm (stripped strings, -18 LU)
- CTA: Minimal (pad only, -24 LU)

**Text & Graphics:**
- Captions: "They hit the panic button" appears 0.5s after VO
- Data cards: "$4.8B" appears as counter when VO says "billion"
- Lower thirds: "REUTERS Nov 24, 2026" persists for 4s, then transitions

**Pacing:**
- Hook: 1 cut, 2.5s (slow)
- Conflict: 3 cuts, 1.5s each (fast)
- Peak: 1 cut, 2.5s hold (emphasis)
- Total: 44.03s video

---

## Implementation Checklist

### Phase 1: Layers (Complete ✓)
- [x] Create `shorts/layers/` package
- [x] Implement `NarrativeLayer`
- [x] Implement `VisualLayer`
- [x] Implement `AudioLayer`
- [x] Implement `TextLayer`
- [x] Implement `PacingLayer`
- [x] Implement `LayerOrchestrator`
- [x] Integrate into `auto.py`

### Phase 2: Rendering (In Progress)
- [ ] Update `compose.py` to use `visual.compositions`
- [ ] Update `compose.py` to use `pacing.shot_durations`
- [ ] Update `graphics/captions.py` to use `text.captions` with 0.5s offset
- [ ] Update `graphics/cards.py` to use `text.data_cards` with colors/animations
- [ ] Update `sound.py` to use `audio.music_stems` (different per act)
- [ ] Update `sound.py` to use `audio.silence_moments`
- [ ] Add emphasis effects (zoom, pan, color grade) based on `pacing.emphasis_moments`

### Phase 3: Validation (Pending)
- [ ] Test on Microsoft story (verify all layers generate)
- [ ] Test on SanDisk story
- [ ] Verify rendering uses all layer metadata
- [ ] Check video output quality and pacing

---

## Key Design Decisions

**Why layers are independent:**
- Each layer can be tuned separately without affecting others
- Future AI models can enhance one layer (e.g., better music selection)
- Enables A/B testing (e.g., fast pacing vs. slow pacing)

**Why layers are coordinated:**
- Unified timeline prevents conflicts (caption over silence, music over SFX)
- Emotional arc is shared (all layers reinforce hook→peak→resolution)
- Validation catches timing issues early

**Why all metadata is embedded in story.json:**
- Story is fully self-documenting (no external config needed)
- Easy to debug (read story, see exact timing decisions)
- Supports offline rendering (no API calls needed during render)
- Enables hand-editing (creative director can tweak layer values)

---

## Future Extensions

### Adapt Layers to Story Type
- News stories: conflict-focused (longer conflict, shorter setup)
- Explainers: setup-focused (longer setup, shorter conflict)
- Product launches: resolution-focused (long resolution, quick conflict)

### AI-Driven Enhancements
- Use vision model to validate Pexels clips against shot type (fix F2)
- Use LLM to generate narrative arc without beats (experiment)
- Use audio synthesis to create custom music stems per act
- Use video ML to detect key moments for emphasis insertion

### Merge with Fact-Checking (F1)
- Add `verification_layer` that validates claims against fetched URLs
- Each claim tied to source URL in unified timeline
- Color-code text cards (green=verified, yellow=attributed, red=unverified)

---

## Troubleshooting

**Q: Layers don't match the actual video duration?**
A: Check `pacing.total_video_duration_s` vs. actual render time. Likely cause: shot durations in `pacing.shot_durations` need adjustment.

**Q: Music changes abruptly instead of crossfading?**
A: `sound.py` needs to use `audio.music_stems` and implement 500ms crossfade between stems.

**Q: Captions appear at wrong time?**
A: Verify `graphics/captions.py` uses `text.captions[i]["at_second"]` (0.5s offset) instead of beat start time.

**Q: Too many cuts in one section?**
A: Check `pacing.cut_pacing[i]["tempo"]`. If "fast" but should be "slow", check beat_to_act assignment in narrative layer.

---

**Version:** 1.0
**Last Updated:** 2026-11-25
**Status:** Fully implemented, awaiting render integration
