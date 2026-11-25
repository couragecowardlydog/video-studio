# Integration Checklist: Layers → Rendering Pipeline

**Goal**: Make compose.py, sound.py, and graphics/ consume layer metadata instead of using hardcoded defaults.

**Status**: 🔄 IN PROGRESS  
**Completion**: 0/15 tasks  

---

## Overview

The 5 layers are fully generated and embedded in story.json. Now we need to wire them into the rendering pipeline:

```
story.json (with layers metadata)
      ↓
compose.py ← read visual + pacing layers
      ↓
graphics/ ← read text layer
      ↓
sound.py ← read audio layer
      ↓
ffmpeg → final video.mp4
```

This checklist breaks down each integration task.

---

## Phase 1: Compose (Video Editing)

### Task 1.1: Use `visual.compositions` for shot types
**What**: compose.py should read shot type (establishing, montage, cutaway, insert) instead of hardcoding

**Where**: `shorts/compose.py` - clip selection logic

**Current**: 
```python
# Today: hardcoded "establishing" or hardcoded montage
shot_type = "establishing"  # ← hardcoded
```

**New**:
```python
# After: read from layer
composition = story["layers"]["visual"]["compositions"][beat_index]
shot_type = composition["shot_type"]  # "establishing", "montage", "cutaway", etc.
```

**Validation**: 
- [ ] Story JSON has `layers.visual.compositions[beat_index].shot_type`
- [ ] compose.py reads it
- [ ] Output video uses correct shot types (establish for hook, montage for conflict, etc.)

**Status**: ⏳ PENDING

---

### Task 1.2: Use `visual.compositions[].motion` for camera movement
**What**: compose.py should apply motion (push_in_2s, zoom_in_1s, static, cuts_0.3s_per_clip) to clips

**Where**: `shorts/compose.py` - clip transformation logic

**Current**:
```python
# Today: no motion applied, all clips static
clip = ffmpeg.input(clip_path)
```

**New**:
```python
# After: read motion type and apply
motion = composition["motion"]  # "push_in_2s", "zoom_in_1s", "static", etc.
if motion == "push_in_2s":
    clip = apply_push_in(clip, duration_s=2.0)
elif motion == "zoom_in_1s":
    clip = apply_zoom_in(clip, duration_s=1.0)
elif motion == "cuts_0.3s_per_clip":
    # For montage: cut clips every 0.3s
    pass  # Already handled by clip selection
```

**Motion Functions Needed**:
- `apply_push_in(clip, duration_s)` → Zoom 100% → 120% over Ns
- `apply_zoom_in(clip, duration_s)` → Zoom 100% → 150% over Ns
- Already have: static (no change), montage cuts (pre-selected)

**Validation**:
- [ ] Hook shows slow push-in (2s)
- [ ] Conflict shows fast cuts (0.3s per clip)
- [ ] Peak shows hold (static, no motion)

**Status**: ⏳ PENDING

---

### Task 1.3: Use `visual.compositions[].color_grade` for color correction
**What**: compose.py should apply saturation, brightness, contrast, temperature to clips

**Where**: `shorts/compose.py` - color correction pipeline

**Current**:
```python
# Today: no color grading
```

**New**:
```python
# After: read color grade and apply
color = composition["color_grade"]  # {saturation: 10, contrast: 1.15, temp_k: 5600}
clip = apply_saturation(clip, color["saturation"])  # +10% = more vibrant
clip = apply_contrast(clip, color["contrast"])      # 1.15 = 15% boost
clip = apply_temp(clip, color["temp_k"])           # 5600K = warm
```

**Color Grade Rules**:
- **Hook/Peak**: +10-15% saturation (exciting), high contrast 1.2+
- **Conflict**: -10% saturation (gritty, serious)
- **Resolution**: +10% saturation, warm tone (5600-6000K)

**Validation**:
- [ ] Hook/Peak look vibrant and punchy
- [ ] Conflict looks desaturated (serious tone)
- [ ] Resolution feels warm/hopeful

**Status**: ⏳ PENDING

---

### Task 1.4: Use `pacing.shot_durations` for clip timing
**What**: compose.py should trim/speed clips to match target durations from pacing layer

**Where**: `shorts/compose.py` - clip duration logic

**Current**:
```python
# Today: each clip gets full duration or hardcoded value
duration = beat_duration or 2.5  # ← hardcoded
```

**New**:
```python
# After: read from pacing layer
shot_duration = story["layers"]["pacing"]["shot_durations"][beat_index]["duration"]
clip = clip.set_duration(shot_duration)
```

**Validation**:
- [ ] Hook: 2.5s (slow, grab attention)
- [ ] Conflict beats: 2.0s (fast, build energy)
- [ ] Peak: 2.5s (hold, emphasize)
- [ ] Total video duration matches `pacing.total_video_duration_s`

**Status**: ⏳ PENDING

---

### Task 1.5: Add emphasis effects from `pacing.emphasis_moments`
**What**: compose.py should apply emphasis effects (zoom, hold, pan) at specified times

**Where**: `shorts/compose.py` - new emphasis_effects function

**Current**:
```python
# Today: no emphasis effects
```

**New**:
```python
# After: apply emphasis effects from pacing layer
for emphasis in story["layers"]["pacing"]["emphasis_moments"]:
    beat_idx = emphasis["beat_index"]
    effect_type = emphasis["type"]  # "zoom_in", "hold", "slow_push_in", "pan"
    at_second = emphasis["at_second"]
    intensity = emphasis["intensity"]  # 0.0-1.0
    
    if effect_type == "zoom_in":
        apply_zoom(clip, start_time=at_second, intensity=intensity)
    elif effect_type == "hold":
        # Freeze frame for specified duration
        apply_hold(clip, start_time=at_second, duration=emphasis["duration"])
    elif effect_type == "slow_push_in":
        apply_push_in(clip, start_time=at_second, duration=emphasis["duration"])
```

**Emphasis Types Needed**:
- `zoom_in`: 100% → (100% + intensity*50%) zoom over duration
- `hold`: Freeze frame (no motion) for duration
- `slow_push_in`: Gradual zoom in over duration
- `pan`: Pan left/right across static image

**Validation**:
- [ ] Hook shows slow push-in (0.5-2.5s)
- [ ] Data-heavy beats show zoom-in on stats
- [ ] Peak moment shows hold (no cutting away)

**Status**: ⏳ PENDING

---

## Phase 2: Graphics (Text & Overlays)

### Task 2.1: Use `text.captions` with 0.5s offset
**What**: graphics/captions.py should read caption timing from layer (not VO start time)

**Where**: `shorts/graphics/captions.py`

**Current**:
```python
# Today: caption appears at beat start (synchronized with VO)
caption_at_second = beat_start_time
```

**New**:
```python
# After: caption appears 0.5s AFTER VO starts (desynchronized for clarity)
caption_data = story["layers"]["text"]["captions"][caption_index]
caption_at_second = caption_data["at_second"]  # Already has 0.5s offset baked in
duration = caption_data["duration"]
animation_in = caption_data["animation"]  # "fade_in_200ms"
animation_out = caption_data["exit_animation"]  # "fade_out_200ms"

# Apply fade-in, hold, fade-out
clip = clip.set_start_at(caption_at_second)
clip = apply_fade_in(clip, duration_ms=200)
clip = clip.set_duration(duration)
clip = apply_fade_out(clip, duration_ms=200)
```

**Key Rule**: Caption `at_second` is 0.5s AFTER VO starts (this prevents "read + listen" overload)

**Validation**:
- [ ] Hook caption: Appears 0.5s after VO (not at beat 0.0s)
- [ ] All captions: Fade in 200ms, hold, fade out 200ms
- [ ] Text legible at 1080p (max 7 words/line, 2 lines)

**Status**: ⏳ PENDING

---

### Task 2.2: Use `text.data_cards` with animated counters
**What**: graphics/cards.py should read data card metadata and apply animation (counter_up, counter_down)

**Where**: `shorts/graphics/cards.py` - new animated data card function

**Current**:
```python
# Today: static data card (just display the number)
card_text = "$4.8B"
```

**New**:
```python
# After: animated counter that rises over time
data_card = story["layers"]["text"]["data_cards"][card_index]
primary = data_card["primary"]  # "$4.8B"
secondary = data_card["secondary"]  # "In losses"
animation = data_card["animation"]  # "counter_up_2s"
color = data_card["color"]  # "red", "green", "blue"
at_second = data_card["at_second"]

# Extract number from primary (e.g., 4.8 from "$4.8B")
num_value = extract_number(primary)
suffix = extract_suffix(primary)  # "B"

# Animate counter from 0 to num_value over animation duration
animate_counter(start_value=0, end_value=num_value, suffix=suffix, 
                animation_type=animation, color=color, at_second=at_second)
```

**Animation Types**:
- `counter_up_2s`: Count from 0 to value over 2 seconds
- `counter_down_2s`: Count down over 2 seconds
- `pop_in_1s`: Instant reveal with scale animation

**Color Mapping**:
- `red`: Critical/urgent (#FF4444)
- `green`: Positive/recovery (#44FF44)
- `blue`: Neutral/informational (#4444FF)
- `yellow`: Warning (#FFFF44)

**Validation**:
- [ ] Data cards show animated counters (not static)
- [ ] Counter timing matches VO mention (synchronized)
- [ ] Color matches context (red for losses, green for gains)

**Status**: ⏳ PENDING

---

### Task 2.3: Use `text.lower_thirds` for source attribution
**What**: graphics/lower_thirds.py should read source metadata and display for 3-5s

**Where**: `shorts/graphics/lower_thirds.py`

**Current**:
```python
# Today: might be missing or hardcoded
```

**New**:
```python
# After: read from layer
lower_third = story["layers"]["text"]["lower_thirds"][lt_index]
text = lower_third["text"]  # "Reuters"
subtext = lower_third["subtext"]  # "Nov 24, 2026"
duration = lower_third["duration"]  # 4.0s (3-5s range)
at_second = lower_third["at_second"]

# Display at bottom-right, 3-5s hold, fade in/out 200ms
render_lower_third(text=text, subtext=subtext, 
                   at_second=at_second, duration=duration)
```

**Lower Third Rules**:
- Persist 3-5s per section (one per beat with source)
- Position: bottom-right corner
- Font: Small (14pt) for source, 24pt for subtext if data

**Validation**:
- [ ] Lower thirds appear for each sourced beat
- [ ] Persist long enough to read (3-5s)
- [ ] Fade in/out smoothly

**Status**: ⏳ PENDING

---

## Phase 3: Sound (Audio Mix)

### Task 3.1: Use `audio.music_stems` for per-act music selection
**What**: sound.py should load different music stems per narrative act (not flat bed)

**Where**: `shorts/sound.py` - music stem selection

**Current**:
```python
# Today: single music bed for entire video
background_music = load_music("background_music_120bpm.mp3")
```

**New**:
```python
# After: select music stem per act
act_to_stem = story["layers"]["audio"]["music_stems"]  # {HOOK: {...}, CONFLICT: {...}, ...}

for beat_index, beat in enumerate(beats):
    act = story["layers"]["narrative"]["beat_to_act"][beat_index]
    stem_config = act_to_stem[act]
    
    music_path = select_music_by_act(act, stem_config["instruments"], stem_config["bpm"])
    gain_db = stem_config["gain_db"]  # -20 LU (sparse) to -3 LU (intense)
    
    add_music_stem(music_path, start_time=beat_start_time, 
                   end_time=beat_end_time, gain_db=gain_db)
```

**Music Stem Strategy**:
- Each act has different instruments, BPM, intensity
- Example:
  - HOOK: Sparse strings + pad (BPM 60, -20 LU)
  - CONFLICT: Drums + bass + strings (BPM 120, -8 LU)
  - PEAK: Full orchestral swell (BPM 120, -3 LU)
  - RESOLUTION: Calm strings (BPM 60, -18 LU)

**Implementation Option 1**: Use Freesound API to fetch stems per act  
**Implementation Option 2**: Pre-generate 10 stems per act, have lookup table

**Validation**:
- [ ] Hook feels sparse (slow, attention-grabbing)
- [ ] Conflict feels intense (drums, fast)
- [ ] Peak feels climactic (full mix)
- [ ] Resolution feels calm (stripped back)

**Status**: ⏳ PENDING

---

### Task 3.2: Implement crossfade between music stems
**What**: sound.py should crossfade music when switching acts (not abrupt cut)

**Where**: `shorts/sound.py` - new crossfade_stems function

**Current**:
```python
# Today: abrupt cut between beats
stem1.end_time = beat1_end
stem2.start_time = beat2_start
```

**New**:
```python
# After: 500ms crossfade when act changes
crossfade_duration_ms = 500

for i, beat in enumerate(beats[:-1]):
    current_act = beat_to_act[i]
    next_act = beat_to_act[i + 1]
    
    if current_act != next_act:
        # Act boundary: crossfade out current, fade in next
        fade_out(music_stems[i], end_time=beat_end - crossfade_duration_ms/1000)
        fade_in(music_stems[i+1], start_time=beat_end - crossfade_duration_ms/1000)
```

**Validation**:
- [ ] Music transitions smooth (no clicks or abrupt cuts)
- [ ] Crossfade duration ~500ms (not too long, not too short)

**Status**: ⏳ PENDING

---

### Task 3.3: Use `audio.sfx_strategy` for sound effects
**What**: sound.py should place SFX (whoosh, riser, impact, drop) at specified times

**Where**: `shorts/sound.py` - new sfx_placement function

**Current**:
```python
# Today: no SFX
```

**New**:
```python
# After: read and place SFX from audio layer
for sfx_cue in story["layers"]["audio"]["sfx_strategy"]["cues"]:
    beat_idx = sfx_cue["beat_index"]
    at_second = sfx_cue["at_second"]
    sfx_type = sfx_cue["type"]  # "whoosh", "riser", "impact", "drop"
    duration_ms = sfx_cue["duration_ms"]
    purpose = sfx_cue["purpose"]  # "transition", "emphasize_stat", "tension_build"
    
    sfx_path = load_sfx(sfx_type)  # e.g., "sfx/whoosh_300ms.wav"
    add_sfx(sfx_path, at_time=at_second, volume=get_sfx_volume(purpose))
```

**SFX Library Needed**:
- `whoosh_300ms.wav`: Smooth transition (300ms)
- `riser_1500ms.wav`: Build tension (1.5s)
- `impact_500ms.wav`: Emphasize stat reveal (500ms)
- `drop_300ms.wav`: Post-peak punctuation (300ms)

**Purpose-to-Volume Mapping**:
- `transition`: -18 LU (subtle)
- `emphasize_stat`: -12 LU (noticeable)
- `tension_build`: -8 LU (prominent)

**Validation**:
- [ ] SFX appear at correct times
- [ ] No overlap with VO
- [ ] Volume appropriate to purpose

**Status**: ⏳ PENDING

---

### Task 3.4: Use `audio.silence_moments` for intentional pauses
**What**: sound.py should mute audio at specified moments for emphasis

**Where**: `shorts/sound.py` - new silence_placement function

**Current**:
```python
# Today: continuous audio (never silence)
```

**New**:
```python
# After: apply silence from audio layer
for silence in story["layers"]["audio"]["silence_moments"]:
    at_second = silence["at_second"]
    duration = silence["duration"]  # Usually 0.5s
    reason = silence["reason"]  # "hook_landing", "peak_emphasize", etc.
    
    # Mute VO + music for duration
    mute_vo(start=at_second, duration=duration)
    mute_music(start=at_second, duration=duration)
```

**Silence Rules**:
- 2-3 strategic pauses per video (usually 0.5s each)
- Placed after hook landing (impact)
- Placed before key reveal (suspense)
- Makes VO impact harder when sound returns

**Validation**:
- [ ] Silence appears at hook landing (after "Your holiday plan... upended?")
- [ ] Duration ~0.5s (not too long, not too short)
- [ ] VO resumes after silence with impact

**Status**: ⏳ PENDING

---

## Phase 4: Integration Testing

### Task 4.1: End-to-end story → video test
**What**: Generate Thanksgiving story, render video, verify all layers applied

**How**:
1. Run `python -m shorts.auto` to generate story with layers
2. Run `python -m shorts.compose stories/auto_thanksgiving*.json` 
3. Run `python -m shorts.sound stories/auto_thanksgiving*.json`
4. Check output video visually:
   - [ ] Hook shows slow push-in
   - [ ] Conflict shows fast montage cuts
   - [ ] Data cards have animated counters
   - [ ] Music changes per act (not flat bed)
   - [ ] Captions appear 0.5s after VO
   - [ ] Lower thirds persist 3-5s
   - [ ] SFX punctuate transitions
   - [ ] Strategic silence after hook

**Validation Checklist**:
- [ ] Duration matches `pacing.total_video_duration_s` (±1s tolerance)
- [ ] Video exports without errors
- [ ] Audio levels: VO -6 LU, music -8 to -3 LU, SFX -18 to -8 LU

**Status**: ⏳ PENDING

---

### Task 4.2: Create debugging guide
**What**: Document how to troubleshoot when layers don't translate to video

**Example issues**:
1. **Pacing doesn't match**: Check `shot_durations` vs. actual render time
2. **Music too loud**: Check `audio.music_stems[act].gain_db`
3. **Captions at wrong time**: Check `text.captions[i].at_second` (should be 0.5s offset)
4. **No emphasis effects**: Check if compose.py is reading `pacing.emphasis_moments`

**Debug Workflow**:
```bash
# 1. Generate story and inspect layers
jq '.layers | keys' stories/auto_thanksgiving*.json

# 2. Check specific layer
jq '.layers.visual.compositions' stories/auto_thanksgiving*.json

# 3. Check unified timeline
jq '.unified_timeline | length' stories/auto_thanksgiving*.json

# 4. Render and check output
python -m shorts.compose stories/auto_thanksgiving*.json --debug

# 5. Check audio mix
python -m shorts.sound stories/auto_thanksgiving*.json --debug
```

**Status**: ⏳ PENDING

---

## Completion Tracking

### Phase 1: Compose (Video Editing)
- [ ] 1.1: Shot type selection
- [ ] 1.2: Motion application (push_in, zoom, cuts)
- [ ] 1.3: Color grading
- [ ] 1.4: Shot duration trimming
- [ ] 1.5: Emphasis effects (zoom, hold, pan)

**Progress**: 0/5 ✗

### Phase 2: Graphics (Text & Overlays)
- [ ] 2.1: Captions with 0.5s offset
- [ ] 2.2: Animated data cards
- [ ] 2.3: Lower thirds for source attribution

**Progress**: 0/3 ✗

### Phase 3: Sound (Audio Mix)
- [ ] 3.1: Per-act music stem selection
- [ ] 3.2: Crossfade between stems
- [ ] 3.3: SFX placement (whoosh, riser, impact, drop)
- [ ] 3.4: Strategic silence

**Progress**: 0/4 ✗

### Phase 4: Integration Testing
- [ ] 4.1: End-to-end story → video test
- [ ] 4.2: Debugging guide

**Progress**: 0/2 ✗

---

## Overall Completion

**Total Tasks**: 15  
**Completed**: 0  
**In Progress**: 0  
**Pending**: 15  

**Completion**: 0% ⏳

---

## How to Use This Checklist

1. **Pick one task** from above (e.g., Task 1.1)
2. **Follow the instructions** (read current, understand new, implement)
3. **Mark checkbox** `[x]` when done
4. **Test validation**: Run the checks listed
5. **Move to next task** when validation passes

**Estimated effort**: ~2-3 hours per phase (8-10 hours total)

---

## Notes

- Each task is independent (can do them in any order)
- Validation should be done immediately (don't skip!)
- If a task fails validation, debug before moving on
- Some tasks (e.g., 3.1) may need new SFX/music library files

---

**Last Updated**: 2026-11-25  
**Status**: 🔄 Ready to start integration  
**Next Step**: Pick Task 1.1 and implement
