"""Story file -> documentary-style vertical Short, edited the way a human editor would.

    .venv/bin/python -m shorts stories/sandisk.json

Everything a render produces goes to runs/<run_id>/ (video.mp4, preview, contact sheet, credits,
story.json, build/ intermediates); see shorts/runs.py. Stages:
  narration  TTS take (ai.json speech role) -> word alignment -> pause edit (tightened gaps, deliberate beats)
  timeline   cuts on VO line onsets and on chosen words; montages; punch-ins on emphasis words
  footage    Pexels clips, best window per shot, exposure matched, push-in/pull-out motion,
             optional seamless loop (end shot flows into the first frame)
  graphics   cards (hook/title/text/stat/headline/end), data charts, word-by-word captions
  compose    graphics piped frame-by-frame over the footage, light film grain
  sound      narration + edited music bed (ending back-timed, drop at the turn) + ambience
             + SFX roles (whoosh/hit/riser/drop) with variants, mixed to -14 LUFS
  output     mp4, contact sheet, credits

AI calls go through shorts.ai: roles in ai.json (fast, smart, embed, speech, search) map to
provider adapters; `python -m shorts.ai --ping` checks them. Usage/cost: build/ai_usage.jsonl.
"""
