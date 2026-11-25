# Creative Video Layering: Professional Editor's Approach

## Executive Summary

Professional video editors don't just sequence clips. They orchestrate **5+ parallel layers**, each with its own timeline, pacing, and emotional arc. When these layers sync and contrast intentionally, the result feels **human-crafted, not automated**.

This document maps how a creative director would structure your pipeline to match professional editing standards.

---

## The 5 Core Layers (Professional Video Stack)

```
┌─────────────────────────────────────────────────────────────┐
│ Layer 1: NARRATIVE STRUCTURE (the story spine)              │
│ - Hook (2-3s) | Setup (4s) | Conflict (8s) | Resolution (4s) │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ Layer 2: VISUAL (B-roll, graphics, motion)                  │
│ - Master shot (wide) | Cutaways | Inserts | Graphics        │
│ - Pacing: cuts on key VO moments, not evenly                │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ Layer 3: AUDIO (VO, music, sound design)                    │
│ - Primary VO (locked to narrative) | Music bed | SFX        │
│ - Dynamics: VO drives, music supports, SFX punctuates       │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ Layer 4: TEXT & GRAPHICS (captions, data viz, motion)       │
│ - On-screen captions | Data cards | Lower thirds            │
│ - Timing: reveal AFTER VO says it, not at start             │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ Layer 5: PACING & EMPHASIS (dynamic effects)                │
│ - Timing (cuts, pauses, beats) | Zoom/pan | Color grades   │
│ - Emotion: scary → cut faster; important → slow/hold        │
└─────────────────────────────────────────────────────────────┘
```

---

## Layer 1: Narrative Structure (The Story Spine)

### Current State (Yours)
- 8 beats in linear order
- Each beat has a VO line, visual cue, source
- No explicit pacing or emotional arc

### Professional Approach
Editors think in **acts**, not beats:

| Act | Duration | Purpose | Tone | Cut Frequency |
|-----|----------|---------|------|-----------------|
| **Hook** | 2–3s | Grab attention | Shocking/surprising | 1–2 cuts (slow) |
| **Setup** | 3–4s | Establish stakes | Curious/concerned | 1–2 cuts (slow) |
| **Conflict** | 6–10s | Build tension | Urgent/urgent | 2–4 cuts (medium) |
| **Peak** | 2–3s | Climax moment | Intense/peak energy | 1–2 cuts (slow, hold) |
| **Resolution** | 3–4s | Answer/conclusion | Hopeful/uncertain | 1–2 cuts (slow) |
| **CTA** | 1–2s | Call to action | Direct | 1 static shot |

**Example (SanDisk story):**
- **Hook (2s):** "SanDisk's data centers crashed" — wide shot of server room on fire
- **Setup (3s):** "50+ million users lost access" — data flowing, error screens
- **Conflict (8s):** Timeline of failures, ransomware hypothesis, stock tanking
- **Peak (2s):** Dramatic moment: "Billions in losses in 2 hours"
- **Resolution (3s):** Company response, legal implications
- **CTA (2s):** "Tell me in comments: what should they have done?"

**Implementation:**
Add to story schema:
```json
{
  "narrative_arc": {
    "act": "conflict",
    "pacing_bpm": 120,
    "cuts_per_second": 1.5,
    "emotional_intensity": 0.8
  }
}
```

---

## Layer 2: Visual Composition (B-Roll + Graphics)

### Current State
- 1 Pexels clip per beat
- No composition hierarchy (master shot, cutaway, insert)
- No visual rhythm or depth

### Professional Approach

**Three-Shot Rule:**
Every 3–4 seconds, the visual **must change** (cut, pan, zoom, or graphic enter). This creates rhythm.

**Visual Hierarchy:**
```
PRIMARY VISUAL (70% screen)       SECONDARY VISUAL (20% screen)    TERTIARY (10%)
├─ Master shot (wide context)    ├─ Cutaway (specific detail)      ├─ Lower third text
├─ Medium shot (action focus)    ├─ Insert (close-up)              ├─ Data card
└─ Close-up (emotion/detail)     └─ Motion graphic                  └─ Icon/logo

Example timeline:
0–2s: Master (server room establishing) + Lower third: "SanDisk Data Center"
2–4s: Cut to Close-up (blinking lights) + Insert: "Real-time error logs"
4–6s: Motion graphic (data drain animation) + Lower third: "50M users affected"
```

**Visual Cues to Implement:**

| Shot Type | Use Case | Duration | Motion |
|-----------|----------|----------|--------|
| **Establishing** | First beat in a sequence | 2–3s | Slow pan/zoom-in |
| **Cutaway** | Explain a detail | 1–2s | Static or slight pan |
| **Insert** | Show close-up (data, face, screen) | 0.5–1.5s | Slow zoom-in |
| **Motion Graphic** | Abstract concept (stock chart, data flow) | 1–2s | Animated reveal |
| **B-Roll Montage** | Rapid cuts (many clips in 2–3s) | 0.3–0.5s per clip | Fast cuts |

**Addition to story schema:**
```json
{
  "beats": [
    {
      "vo": "SanDisk's data centers crashed",
      "shot_type": "establishing",
      "duration": 2.5,
      "motion": "slow_zoom_in",
      "composition": {
        "primary": "pexels_clip_xyz",
        "secondary": "lower_third_text",
        "tertiary": "logo"
      }
    }
  ]
}
```

---

## Layer 3: Audio Design (VO + Music + SFX)

### Current State
- VO locked to script
- Background music (single bed, flat)
- SFX per beat type (whoosh, hit, riser)
- No sidechain ducking or dynamic response

### Professional Approach

**Audio is not a layer you add; it's the foundation you build everything on.**

```
Timeline:
0s     2s         4s          6s          8s          10s
│      │          │           │           │           │
VO  "Crashed" "50M users"  "Stock fell"  "Response"  "What now?"
│      │          │           │           │           │
Music ━━━━━━━ [ducked] ━━━━━━ [swell] ━━━━ [drop] ━━━━
│      │          │           │           │           │
SFX    whoosh    impact       hit         riser      resolve
```

**Audio Layer Rules:**

1. **VO is the Master**
   - Everything else serves the dialogue
   - Music swells UNDER key phrases, ducks AFTER
   - SFX punctuates but never competes

2. **Music Dynamics**
   - Different for each act (not flat one bed):
     - Hook: sparse, curious (single instrument)
     - Setup: building (more layers added)
     - Conflict: intense, driving (drums, bass prominent)
     - Peak: climax (full mix + dramatic swell)
     - Resolution: calm, hopeful (stripped back)
   - Gain: varies from -20 LU to -6 LU to match VO intensity

3. **SFX Strategy** (not random taps)
   - **Whoosh**: transitions between ideas (before cut)
   - **Impact**: when stat appears (synchronized with graphics)
   - **Riser**: building tension (before conflict peak)
   - **Drop**: release (after climax)
   - **Ambience**: subtle hum under silence (no dead air)

4. **Silence is Powerful**
   - 0.5–1s of silence before/after a key line makes it stick
   - Use it 2–3 times per video for emphasis

**Addition to story schema:**
```json
{
  "audio_design": {
    "music": {
      "act_1_hook": {"tempo": 80, "instruments": "strings", "gain": -20},
      "act_2_setup": {"tempo": 90, "instruments": "strings+piano", "gain": -15},
      "act_3_conflict": {"tempo": 120, "instruments": "full", "gain": -6},
      "peak_swell": {"timestamp": "6s", "gain": -3, "duration": 2},
      "resolution": {"tempo": 80, "gain": -18}
    },
    "sfx": [
      {"beat_index": 0, "type": "whoosh", "timing": "before_cut"},
      {"beat_index": 2, "type": "impact", "timing": "sync_to_stat"},
      {"beat_index": 4, "type": "riser", "timing": "builds_1s"}
    ]
  }
}
```

---

## Layer 4: Text & Graphics (Information Design)

### Current State
- Word-by-word captions follow VO
- Lower thirds show source (static)
- Data cards display stats (static)
- No visual hierarchy for information

### Professional Approach

**Text must be READABLE, not distracting:**

1. **On-Screen Captions**
   - Appear 0.5s AFTER VO says the line (not before)
   - Fade out 0.5s AFTER VO ends
   - Font: bold, sans-serif, high contrast, 20–30pt
   - Max 7 words per line, max 2 lines
   - Animation: fade-in (200ms), not zoom/rotate

2. **Lower Third (Persistent ID)**
   - Company name + role/metric
   - Stays for 3–5s, then transitions to next
   - Color: brand color if available, else neutral (black/white)
   - Format: "SANDISK | Stock $4.80" (not full sentence)

3. **Data Cards (Standalone Graphics)**
   - Appear on "stat" beats only
   - Format: Big number + small label + unit
   - Animation: counter (numbers count up), bar chart (grows), or reveal
   - Duration: 2–3s (time to read + absorb)
   - Color: use color psychology (red=crisis, green=recovery, blue=neutral)

4. **Information Hierarchy**
   ```
   MOST IMPORTANT          SECONDARY               TERTIARY
   Big stat (72pt)         Context (28pt)          Source (14pt)
   "50 MILLION"            "Users affected"        "Reuters, Nov 24"
   
   Color: Red              Color: White            Color: Gray
   Position: Center        Position: Sub-center    Position: Bottom-right
   Duration: 3s            Duration: 3s            Duration: 3s
   ```

**Addition to story schema:**
```json
{
  "beats": [
    {
      "beat_type": "stat",
      "vo": "50 million users lost access",
      "graphic": {
        "type": "counter_card",
        "primary": "50 MILLION",
        "secondary": "Users affected",
        "tertiary": "Reuters | Nov 24",
        "color": "red",
        "animation": "count_up",
        "duration": 3.0,
        "entrance_delay": 0.5,
        "exit_delay": 0.5
      }
    }
  ]
}
```

---

## Layer 5: Pacing & Emphasis (Dynamic Effects)

### Current State
- Even cuts (Pexels clips hold same duration)
- No zoom/pan motion
- No color grading or brightness adjustments
- No temporal pacing (all beats feel the same speed)

### Professional Approach

**Cutting Rhythm:**
- **Hook (attention-grab):** 1–2 cuts (slow, deliberate)
- **Setup:** 1–2 cuts (let audience orient)
- **Conflict (build tension):** 2–4 cuts (faster, shorter holds)
- **Peak (climax):** 1–2 cuts (hold, don't cut away; let it breathe)
- **Resolution:** 1–2 cuts (slower again; return to calm)

**Motion Within Shots:**
- **Establishing:** Slow push-in (2–3s move across frame)
- **Insert/Close-up:** Slight zoom (10% over 1s)
- **Motion graphic:** Animated reveal (chart draws, text types)
- **B-Roll montage:** Cut to new clip, stay 0.3–0.5s, cut again

**Color & Brightness:**
- Match exposure across clips (don't jump dark→light)
- Desaturate 10–15% on "concerning" beats (gray tone = seriousness)
- Saturate 10% on "positive" beats (vibrant = optimistic)
- Use color cast: cool/blue for crisis, warm/orange for hope

**Temporal Pacing:**
```
Timeline (SanDisk example):
0–2s: Slow (1 cut)       — Hook establishes the situation
2–5s: Medium (2 cuts)    — Setup provides context
5–13s: Fast (4 cuts)     — Conflict builds energy
13–15s: Slow (hold 1)    — Peak moment, let it land
15–18s: Medium (2 cuts)  — Resolution
18–20s: Slow (1 static)  — CTA
```

**Addition to story schema:**
```json
{
  "pacing": {
    "cuts_per_second": 1.5,
    "average_shot_duration": 0.67
  },
  "beats": [
    {
      "vo": "SanDisk's data centers crashed",
      "shot_duration": 2.5,
      "cut_speed": "slow",
      "motion": "push_in_2s",
      "color_grade": {
        "saturation": -10,
        "brightness": 0,
        "contrast": 1.1
      }
    }
  ]
}
```

---

## Putting It All Together: The Layering Workflow

### Current Pipeline (Linear, Single-Track)
```
1. Story written (8 beats)
2. TTS synthesized
3. Footages downloaded
4. Timeline assembled (beat by beat)
5. Captions added
6. Music layered
7. Export
```

**Problem:** Each layer is independent. No feedback loop. Result feels disjointed.

### Professional Pipeline (Iterative, Multi-Track)

**Phase 1: Narrative Blocking**
- Write story with emotional arc (not just beats)
- Identify where cuts happen, where silence happens
- Assign shot types to each beat
- Approve before moving to visuals

**Phase 2: Visuals First**
- Download/cut visuals to match story timing
- Review cut pacing against VO (does it feel right?)
- Adjust shot order if needed (sometimes better in a different sequence)
- Fix exposures, add motion

**Phase 3: Audio Foundation**
- Lock VO + alignment (must be perfect)
- Build music bed (different sections per act)
- Add SFX punctuation (not random, strategic)
- Test audio → visuals (do they sync emotionally?)

**Phase 4: Text & Graphics**
- Add lower thirds, data cards, captions
- Timing: everything offset 0.5s from VO (not synchronous)
- Test readability (legible at 1080p 30fps?)

**Phase 5: Dynamic Polish**
- Review cut pacing; add/remove cuts based on intensity
- Color-grade for mood
- Add motion (push-ins, pans, zoom) where needed
- Test: does the energy match the narrative arc?

**Phase 6: QA & Export**
- Watch full video 3x (once at normal speed, once at 1.5x, once at 0.75x)
- Check audio levels (no clipping, all layers clear)
- Final export + format for YouTube

---

## Implementation Roadmap for Your Pipeline

### Stage 1: Enhance Story Schema (Priority: HIGH)
Add these fields to story.json:

```json
{
  "narrative_arc": {
    "hook_duration": 2.5,
    "setup_duration": 3.5,
    "conflict_duration": 8.0,
    "peak_duration": 2.0,
    "resolution_duration": 3.0,
    "cta_duration": 2.0
  },
  "visual_strategy": {
    "establishing_shot": "pexels_query",
    "cutaways": ["query1", "query2", "query3"],
    "motion_graphics": ["data_flow", "stock_chart"],
    "montage_beats": [2, 5]
  },
  "audio_design": {
    "music_intensity": {
      "hook": 0.3,
      "setup": 0.5,
      "conflict": 0.9,
      "peak": 1.0,
      "resolution": 0.4
    },
    "silence_moments": [
      {"at_second": 2.0, "duration": 0.5},
      {"at_second": 13.0, "duration": 1.0}
    ],
    "sfx_strategy": "punctuate_key_stats"
  },
  "text_graphics": {
    "lower_thirds": [
      {"beat_index": 0, "text": "SANDISK", "duration": 5.0}
    ],
    "data_cards": [
      {"beat_index": 2, "primary": "50 MILLION", "secondary": "Users affected"}
    ]
  },
  "pacing_curve": {
    "hook": "slow",
    "setup": "medium",
    "conflict": "fast",
    "peak": "slow",
    "resolution": "medium",
    "cta": "slow"
  }
}
```

### Stage 2: Upgrade compose.py (Priority: HIGH)
- Split "add_graphics" into separate layers: lower_thirds, data_cards, captions
- Implement layer timing (offset captions 0.5s from VO)
- Add color grading per beat (desaturate/saturate based on mood)
- Add motion (zoom, pan) based on shot_type

### Stage 3: Upgrade sound.py (Priority: HIGH)
- Different music "stems" per act (not one flat bed)
- Dynamic gain adjustment (music quieter during conflict, louder during resolution)
- Silence insertion at key moments
- SFX timing: sync to graphics enter, not random

### Stage 4: Upgrade footage.py (Priority: MEDIUM)
- Shot type selection (establishing vs. cutaway vs. insert)
- Montage mode: return 5–6 clips, auto-cut to 0.3–0.5s each
- Push-in/pan motion based on shot_type

### Stage 5: Enhance auto.py (Priority: MEDIUM)
- When generating story, ask gpt-5:
  - "What is the emotional arc? Hook → Setup → Conflict → Peak → Resolution."
  - "For each beat, what should the camera show? (Establishing, Cutaway, Insert)"
  - "Where should there be silence?"
  - "What data/chart is relevant?"
- Populate narrative_arc, visual_strategy, audio_design in story.json

---

## Example: Side-by-Side Comparison

### CURRENT OUTPUT (Auto-Generated)
```
Beat 1: "SanDisk's data centers crashed"
  → Pexels: "data center"
  → VO: 2.5s
  → Visual: 1 static clip, holds for 2.5s
  → Audio: Background music plays flat
  → Text: Caption appears immediately
  → Result: Looks like a documentary voiceover, not a story
```

### PROFESSIONAL OUTPUT (Layered)
```
Beat 1: "SanDisk's data centers crashed"
  → Narrative: Hook (grab attention)
  → Visual: Establishing shot (server room), slow push-in
  → Audio: Sparse, curious music (single string instrument)
           Silence 0.5s before VO to let it land
  → Text: Lower third appears 0.5s after VO ("SANDISK | Data Crisis")
  → VO: 2.5s (holds on the word "crashed" for emphasis)
  → Motion: Slight zoom + subtle red color cast
  → Result: Cinematic, human-crafted, emotionally engaging
```

---

## Quick Reference: Layer Priority

| Priority | Layer | Implementation Time | Impact |
|----------|-------|----------------------|--------|
| 1 | Narrative Arc | 1 day (gpt-5 + schema) | Story feels like a story, not a list |
| 2 | Audio Design | 1 day (music stems + SFX timing) | Emotion scales to match visuals |
| 3 | Visual Hierarchy | 0.5 day (shot_type, motion) | Cuts feel intentional |
| 4 | Text Timing | 0.5 day (offset captions, lower thirds) | Information is readable |
| 5 | Pacing Curve | 1 day (cut speed per act) | Energy builds and releases |
| 6 | Color Grading | 1 day (mood-based saturation) | Professional polish |

---

## Conclusion

Your current pipeline is a **working prototype**. To make it feel **human-made**, not automated:

1. **Stop thinking in beats; think in acts** (hook → resolution)
2. **Layer strategically** (narrative drives visuals drives audio)
3. **Use silence and motion** (not every frame is constantly active)
4. **Offset text from VO** (don't just sync to the word)
5. **Vary music intensity** (not a flat bed across the whole video)

The result will be a **video that feels like it was made by a creative director**, even though it was generated by code.

---

**Next Step:** Read `docs/REQUIREMENTS.md` to see which of these layering techniques to implement first.
