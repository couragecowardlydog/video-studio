# Quick Start: Multi-Layer Video Framework

**TL;DR**: The video pipeline now generates stories with 5 coordinated layers that ensure every element (visual, audio, text, pacing) serves the narrative.

---

## What Changed

### Before (Old Pipeline)
```
Story JSON
├─ title
├─ beats: [
│   {"kind": "hook", "text": "...", "vo": "..."},
│   {"kind": "headline", "text": "...", "vo": "..."}
│ ]
└─ metadata
   ↓
   compose.py (hardcoded logic: "use this shot, this duration, this color")
   ↓
   sound.py (flat music bed, no dynamics)
   ↓
   graphics/ (captions at beat start, no animation)
   ↓
   ✅ Video (but feels automated, choices not explained)
```

### After (New Framework)
```
Story JSON
├─ title
├─ beats: [...]
├─ layers (5 coordinated dimensions)
│  ├─ narrative (emotional arc: HOOK→CONFLICT→PEAK→RESOLUTION)
│  ├─ visual (shot type, motion, color per beat)
│  ├─ audio (music stems per act, SFX, silence)
│  ├─ text (captions with 0.5s offset, animated data cards)
│  └─ pacing (shot durations, emphasis moments)
├─ unified_timeline (all events ordered by second)
└─ creative_brief (human-readable strategy)
   ↓
   compose.py (reads: shot_type, motion, color_grade, shot_duration, emphasis)
   ↓
   sound.py (reads: music_stems per act, sfx_cues, silence_moments)
   ↓
   graphics/ (reads: captions with 0.5s offset, animated data_cards, lower_thirds)
   ↓
   ✅ Video (feels intentional, every choice has reasoning)
```

---

## The 5 Layers Explained

### 1. **Narrative** 🎭
*The story structure*

```json
{
  "acts": {
    "HOOK": {"intensity": 0.9, "tone": "shocking", "duration": "2.5s"},
    "CONFLICT": {"intensity": 0.8, "tone": "urgent", "duration": "8.0s"},
    "PEAK": {"intensity": 1.0, "tone": "intense", "duration": "2.0s"},
    "RESOLUTION": {"intensity": 0.6, "tone": "hopeful", "duration": "3.0s"}
  }
}
```

**Drives**: Everything else. Intensity 0.8 → fast cuts, intense music, animated graphics

---

### 2. **Visual** 🎥
*How you see the story*

```json
{
  "compositions": [
    {
      "beat_index": 0,
      "shot_type": "establishing",      // wide context
      "motion": "push_in_2s",            // zoom in over 2 seconds
      "color_grade": {
        "saturation": 10,                // +10% vibrant
        "contrast": 1.15,                // 15% boost
        "temp_k": 5600                   // warm tone
      }
    }
  ]
}
```

**Shot Types**: establishing (wide), cutaway (detail), insert (close-up), montage (fast cuts)

**Motion**: static, push_in, zoom_in, cuts_0.3s_per_clip

---

### 3. **Audio** 🎵
*How you hear the story*

```json
{
  "music_stems": {
    "HOOK": {
      "instruments": ["strings", "pad"],
      "bpm": 60,
      "gain_db": -20                    // sparse, subtle
    },
    "CONFLICT": {
      "instruments": ["drums", "bass", "strings"],
      "bpm": 120,
      "gain_db": -8                     // intense, present
    }
  },
  "silence_moments": [
    {
      "at_second": 2.0,
      "duration": 0.5,
      "reason": "hook_landing"          // emphasis through quiet
    }
  ]
}
```

**Key**: Different music per act (not flat bed). Strategic silence for impact.

---

### 4. **Text & Graphics** 📝
*What you read*

```json
{
  "captions": [
    {
      "beat_index": 0,
      "text": "Your holiday plan... upended?",
      "at_second": 0.5,                 // 0.5s AFTER VO starts (not synchronous!)
      "duration": 2.5
    }
  ],
  "data_cards": [
    {
      "beat_index": 2,
      "primary": "$4.8B",
      "secondary": "In losses",
      "animation": "counter_up_2s",     // animated number
      "color": "red"
    }
  ],
  "lower_thirds": [
    {
      "beat_index": 2,
      "text": "Reuters",
      "subtext": "Nov 24, 2026",
      "duration": 4.0                   // persist 3-5s
    }
  ]
}
```

**Key Rule**: Text appears *delayed* (0.5s offset) to avoid cognitive overload. Data cards animate.

---

### 5. **Pacing** ⏱️
*The rhythm*

```json
{
  "shot_durations": [
    {"beat_index": 0, "duration": 2.5},  // hook holds longer
    {"beat_index": 2, "duration": 2.0}   // conflict cuts faster
  ],
  "emphasis_moments": [
    {
      "beat_index": 2,
      "type": "zoom_in",                 // zoom on stat
      "intensity": 0.9,
      "duration": 1.0
    }
  ]
}
```

**Key**: Hook = slow (1 cut, 2.5s). Conflict = fast (3+ cuts, 1-2s each). Peak = hold (1 cut, 2.5s).

---

## The Unified Timeline

All 5 layers merge into a single master timeline:

```json
{
  "unified_timeline": [
    {"at_second": 0.0, "type": "shot", "shot_type": "establishing", "motion": "push_in_2s"},
    {"at_second": 0.5, "type": "caption", "text": "Your holiday plan... upended?"},
    {"at_second": 0.5, "type": "emphasis", "effect": "slow_push_in", "intensity": 0.6},
    {"at_second": 1.0, "type": "music_stem", "act": "HOOK", "instruments": ["strings"]},
    {"at_second": 2.0, "type": "silence", "duration": 0.5, "reason": "hook_landing"},
    {"at_second": 2.4, "type": "sfx", "sfx_type": "whoosh", "duration_ms": 300},
    {"at_second": 2.5, "type": "shot", "shot_type": "montage", "motion": "cuts_0.3s_per_clip"},
    ...
  ]
}
```

**Single source of truth**: One JSON lists *everything* that happens *when*.

---

## Example: Thanksgiving Story

Generated automatically with:
```bash
python -m shorts.auto
```

Output: `stories/auto_thanksgiving_storm_travel_2026.json`

**Story Structure**:
- **Hook** (0-2.5s): "Your holiday plan... upended?" — Slow push-in, urgent tone
- **Conflict** (2.5-19s): 5 headlines about storm + travel impact — Fast cuts, desaturated colors
- **Resolution** (17-19s): "Travel or wait it out?" — CTA with animation

**Layer Coordination**:
| Beat | Narrative | Visual | Audio | Text | Pacing |
|------|-----------|--------|-------|------|--------|
| 0 (Hook) | CONFLICT (0.8) | Establishing, push_in_2s | Strings -20 LU, BPM 60 | Caption 0.5s offset | 2.5s hold |
| 2-6 (Headlines) | CONFLICT (0.8) | Montage, fast cuts | Drums + Bass -8 LU, BPM 120 | Lower third Reuters 4s | 2.0s cuts |
| 7 (End) | RESOLUTION (0.6) | Insert, zoom | Strings -18 LU, BPM 60 | Caption + CTA | 2.0s hold |

---

## How to Use

### 1. Generate a story with layers
```bash
python -m shorts.auto
# Output: stories/auto_thanksgiving_*.json (with all 5 layers)
```

### 2. Inspect the layers
```bash
# View emotional arc
jq '.layers.narrative.acts' stories/auto_thanksgiving_*.json

# View visual strategy
jq '.layers.visual.compositions[0]' stories/auto_thanksgiving_*.json

# View unified timeline
jq '.unified_timeline | length' stories/auto_thanksgiving_*.json
```

### 3. Render the video
*(Not yet integrated, but ready for implementation)*

```bash
# compose.py should read:
#   - visual.compositions (shot_type, motion, color_grade)
#   - pacing.shot_durations (how long to hold each clip)
#   - pacing.emphasis_moments (zoom, hold, pan effects)

# sound.py should read:
#   - audio.music_stems (different music per act)
#   - audio.silence_moments (when to cut audio)
#   - audio.sfx_strategy (whoosh, riser, impact sounds)

# graphics/ should read:
#   - text.captions (with 0.5s offset)
#   - text.data_cards (animated counters)
#   - text.lower_thirds (source attribution)

python -m shorts.compose stories/auto_thanksgiving_*.json
python -m shorts.sound stories/auto_thanksgiving_*.json
python -m shorts.render  # → final_video.mp4
```

---

## Creative Editor Principles

This framework asks: **"What would a professional video editor do?"**

✅ **Do**:
- Match visual motion to emotional intensity (fast cuts = urgent)
- Use silence strategically (after hook, before reveal)
- Offset text captions 0.5s after VO (reduce cognitive overload)
- Animate data cards (counter rising with audio)
- Change music per act (not flat bed)
- Color-grade per emotional beat (desaturate conflict, saturate peak)

❌ **Don't**:
- Use same shot type for every beat (variety matters)
- Keep music bed constant (dynamics matter)
- Synchronize text with VO (delays matter)
- Keep data cards static (animation matters)
- Apply same color grade everywhere (tone matters)

---

## Next Steps

### For Developers
1. Read [FRAMEWORK.md](./FRAMEWORK.md) — high-level 5-layer concept
2. Read [LAYERS.md](./LAYERS.md) — implementation details per layer
3. Use [INTEGRATION_CHECKLIST.md](./INTEGRATION_CHECKLIST.md) — wire layers into rendering

### For Creative Directors
1. Generate a story: `python -m shorts.auto`
2. Inspect the JSON: `jq '.creative_brief' stories/auto_*.json`
3. Tweak as needed (layer metadata is fully editable)
4. Render: `python -m shorts.render stories/auto_*.json`

### For Product Owners
1. Framework is **stable** and **fully self-documenting** (see story.json)
2. Rendering integration is **15 tasks** in INTEGRATION_CHECKLIST.md
3. Estimated **2-3 hours per task** (8-10 hours total to fully wire)
4. Once integrated, all future videos will use this system

---

## Key Files

| File | Purpose |
|------|---------|
| [FRAMEWORK.md](./FRAMEWORK.md) | Full 5-layer architecture (detailed) |
| [LAYERS.md](./LAYERS.md) | Layer implementation details + examples |
| [CHANGELOG.md](./CHANGELOG.md) | What we built, known issues, next steps |
| [INTEGRATION_CHECKLIST.md](./INTEGRATION_CHECKLIST.md) | 15 tasks to wire layers into rendering |
| [QUICK_START.md](./QUICK_START.md) | This file — high-level overview |
| `shorts/layers/` | Python code for all 5 layers |
| `stories/auto_*.json` | Generated stories with full layer metadata |

---

## FAQ

**Q: Why 5 layers?**  
A: Professional video editors think in layers (narrative, visual, audio, text, timing). We systematized that.

**Q: Why is text delayed 0.5s?**  
A: Prevents "read + listen" overload. Eye catches caption, then hears reinforcing VO.

**Q: Why different music per act?**  
A: Flat bed is boring. Dynamic stems (sparse for setup, intense for conflict) drive emotion.

**Q: Why is this better than templates?**  
A: Templates are rigid ("2.5s shot, then fade"). Layers are intentional (reasoning field on every choice).

**Q: Can I edit layers manually?**  
A: Yes! Story JSON is fully editable. Change shot type, music stem, caption timing—framework handles rest.

---

## Success Metrics

A video built with this framework should:
1. ✅ Feel emotionally coherent (every element serves narrative)
2. ✅ Avoid feeling automated (intentional creative choices)
3. ✅ Hold viewer attention (pacing matched to attention curve)
4. ✅ Be remixable (swap clips, re-record VO, adjust colors—framework stays intact)

---

**Version**: 1.0  
**Status**: Framework Complete, Rendering Integration Pending  
**Built for**: Creators who want intentional, non-AI-feeling content  

**Start here**: `python -m shorts.auto` → see `stories/auto_*.json` → read `creative_brief`
