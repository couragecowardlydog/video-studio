# Quick Start: Multi-Layer Video Pipeline

## 🚀 Generate a Video in 2 Steps

### Step 1: Set Up Environment
```bash
cd ~/Workspace/2.\ Personal/Video-editing
source .venv/bin/activate
export OPENAI_API_KEY="your-api-key"
export PEXELS_API_KEY="your-api-key"
```

### Step 2: Run Pipeline
```bash
python -m shorts stories/sandisk.json
```

Output appears in a new run folder, `runs/<run_id>/video.mp4` (the path is printed at the start).
`python -m shorts.studio runs` lists every run with its status and video.

## 📊 What You Get

| Component | Status | Details |
|-----------|--------|---------|
| **Narration** | ✅ Fully automatic | OpenAI TTS with repair loop, 114/116 words matched |
| **Music** | ✅ Fully automatic | Adaptive per narrative act (hook→setup→conflict→peak→resolution) |
| **SFX** | ✅ Fully automatic | Layer-based sound effects (whoosh, impact, etc.) |
| **Graphics** | ✅ Fully automatic | Lower thirds, captions, grain, color grading |
| **Video** | ✅ Fully automatic | 1080x1920 vertical format, H.264 codec |
| **Audio Mix** | ✅ Fully automatic | AAC 48kHz stereo, properly leveled |

## 📂 Story Structure

Stories are JSON files with these layers:

```json
{
  "title": "Storm Travel Advisory",
  "beats": [
    {
      "kind": "hook",
      "vo": "Your holiday... could face a curveball",
      "text": "Weather alert",
      "queries": ["storm", "travel"]
    }
  ],
  "narration": {
    "provider": "openai",
    "model": "gpt-4o-mini-tts",
    "voice": "cedar"
  },
  "sound": {
    "roles": {
      "whoosh": [{"id": 683096, "gain_db": -11}],
      "hit": [{"id": 701308, "gain_db": -14}]
    }
  },
  "layers": {
    "audio": {
      "music_stems": {
        "hook": {"instruments": ["strings", "pad"], "intensity": 0.3}
      },
      "sfx_cues": [
        {"at_second": 2.5, "type": "whoosh", "purpose": "transition"}
      ]
    }
  }
}
```

## 🎯 Key Features

### Narration with Smart Repair
- If TTS word alignment fails, automatically re-synthesizes problem lines
- Up to 5 repair attempts before graceful fallback
- Shows which words were estimated vs. transcribed

### Graceful Degradation
- Full audio (narration + music + SFX) when all systems work
- Music-only when narration fails
- Pipeline never crashes on audio errors

### Multi-Layer Architecture
- **Narrative**: Story beats with emotional arcs
- **Visual**: Pexels stock footage with timing
- **Text**: Dynamic captions and lower thirds
- **Audio**: Music beds + SFX + narration
- **Graphics**: Grain, color grading, transitions
- **Pacing**: Keyframe-based timing

## 📋 Production Checklist

Before running pipeline:
- [ ] `OPENAI_API_KEY` set for TTS
- [ ] `PEXELS_API_KEY` set for footage
- [ ] Story JSON file created with all layers
- [ ] `.venv/bin/activate` sourced

After generation:
- [ ] Video generated in `runs/<run_id>/video.mp4`
- [ ] Duration matches story beats
- [ ] Audio present (check with QuickTime)
- [ ] All text overlays visible
- [ ] Graphics applied correctly

## 🔧 Troubleshooting

**"TTS alignment failed"**
→ Pipeline automatically retries and uses estimated timings

**"No audio in output"**
→ Check OPENAI_API_KEY is set, TTS synthesis succeeded

**"Wrong footage"**
→ Update `queries` in beat definitions or check PEXELS_API_KEY

**"No music/SFX"**
→ Verify `sound.roles` and `layers.audio` are defined in story JSON

## 📚 Documentation

- **PIPELINE_STATUS.md** - Full system architecture and status
- **docs/CHANGELOG.md** - Latest fixes and improvements  
- **docs/LAYERS.md** - Multi-layer framework specification
- **docs/INTEGRATION_COMPLETE.md** - Feature list and integration guide

## ✨ Example Outputs

Generated test videos:
- `runs/20261125-130649-auto/video.mp4` (Thanksgiving storm travel, 49.4s)
- `runs/20261124-230702-auto/video.mp4` (Microsoft code red outage)

All ready to watch in QuickTime with full audio stack!
