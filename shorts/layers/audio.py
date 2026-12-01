"""Audio layer: music dynamics, SFX strategy, silence planning."""

from typing import Dict, List, Any

from ..design import SECTION_STYLES, section_for
from ..timeline import beat_seconds


class AudioLayer:
    """Builds dynamic audio design strategy."""
    
    def __init__(self):
        self.music_stems = {}
        self.sfx_cues = []
        self.silence_moments = []
    
    def build_from_beats(self, beats: List[Dict[str, Any]], 
                        narrative_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Build audio design strategy.
        
        Args:
            beats: List of beat dicts
            narrative_metadata: Output from NarrativeLayer
            
        Returns:
            Audio layer metadata with music dynamics, SFX, silence
        """
        beat_to_act = narrative_metadata.get("beat_to_act", {})
        acts = narrative_metadata.get("acts", {})
        
        # Build act-specific music stems
        music_stems = {}
        for act_name, act_data in acts.items():
            music_stems[act_name] = self._create_music_stem(act_name, act_data)
        
        # Plan SFX cues synchronized to beats
        sfx_cues = self._plan_sfx(beats, beat_to_act)
        
        # Collect silence moments
        silence_moments = narrative_metadata.get("silence_moments", [])
        
        self.music_stems = music_stems
        self.sfx_cues = sfx_cues
        self.silence_moments = silence_moments
        
        return {
            "music_stems": music_stems,
            "sfx_strategy": {
                "cues": sfx_cues,
                "total_cues": len(sfx_cues),
                "philosophy": "punctuate_key_moments"
            },
            "silence_moments": silence_moments,
            "dynamics": self._build_dynamics(music_stems, acts),
            "mixing_notes": self._mixing_strategy(beat_to_act)
        }
    
    def _create_music_stem(self, act_name: str, act_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create music bed specification for an act.
        
        Strategy is keyed by editorial section, not position in the beat list.
        """
        stems = {
            "hook": {
                "bpm": 60,
                "instruments": ["strings", "pad"],
                "intensity": 0.3,
                "gain_db": -20,
                "description": "Sparse, curious"
            },
            "context": {
                "bpm": 80,
                "instruments": ["strings", "piano", "pad"],
                "intensity": 0.5,
                "gain_db": -15,
                "description": "Building tension"
            },
            "evidence": {
                "bpm": 120,
                "instruments": ["drums", "bass", "strings", "synth"],
                "intensity": 0.9,
                "gain_db": -8,
                "description": "Intense, driving"
            },
            "rehook": {
                "bpm": 110,
                "instruments": ["pad", "percussion"],
                "intensity": 0.7,
                "gain_db": -14,
                "description": "A brief renewed question"
            },
            "turn": {
                "bpm": 140,
                "instruments": ["drums", "bass", "strings", "brass", "synth"],
                "intensity": 1.0,
                "gain_db": -3,
                "swell_at_end": True,
                "description": "Climactic, full"
            },
            "payoff": {
                "bpm": 90,
                "instruments": ["strings", "piano", "pad"],
                "intensity": 0.6,
                "gain_db": -18,
                "description": "Calm, hopeful"
            },
            "ending": {
                "bpm": 60,
                "instruments": ["pad"],
                "intensity": 0.2,
                "gain_db": -24,
                "description": "Minimal, direct"
            }
        }
        return stems.get(act_name, stems["context"])
    
    def _plan_sfx(self, beats: List[Dict[str, Any]], 
                 beat_to_act: Dict[int, str]) -> List[Dict[str, Any]]:
        """
        Plan a restrained cue only at a rehook/turn boundary or a key graphic reveal.
        """
        cues = []
        time = 0.0
        previous = None
        
        for beat_idx, beat in enumerate(beats):
            act_name = beat_to_act.get(beat_idx, section_for(beat=beat, index=beat_idx, total=len(beats)))
            beat_kind = beat.get("kind", "text")
            duration = max(0.5, beat_seconds(beat))
            section_sfx = SECTION_STYLES.get(act_name, {}).get("sfx")
            if previous is not None and act_name != previous and section_sfx:
                cues.append({
                    "beat_index": beat_idx,
                    "at_second": time,
                    "offset_s": 0.0,
                    "type": section_sfx,
                    "duration_ms": 250,
                    "gain_db": -14 if section_sfx == "hit" else -12,
                    "purpose": f"{act_name}_section_change"
                })
            elif beat_kind in ("stat", "chart", "graphic"):
                cues.append({
                    "beat_index": beat_idx,
                    "at_second": time + min(0.4, duration / 3),
                    "offset_s": min(0.4, duration / 3),
                    "type": "hit",
                    "duration_ms": 200,
                    "gain_db": -14,
                    "purpose": "emphasize_graphic"
                })
            previous = act_name
            time += duration
        
        return cues
    
    def _build_dynamics(self, music_stems: Dict[str, Any],
                       acts: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Build dynamic automation curves for music.
        
        Returns timeline of gain, EQ, reverb changes.
        """
        dynamics = {
            "gain_automation": [],
            "eq_automation": [],
            "reverb_automation": []
        }
        
        # Gain automation: transitions between stems
        time = 0.0
        ordered_acts = sorted(acts.items(), key=lambda item: item[1].get("start_beat_index", 0))
        for act_name, act_data in ordered_acts:
            stem = music_stems.get(act_name)
            if not stem:
                continue
            duration = max(0.5, float(act_data.get("duration_target_s", 0.5)))
            
            # Fade in at start
            if time == 0:
                dynamics["gain_automation"].append({
                    "at_second": 0,
                    "gain_db": stem["gain_db"] - 20,
                    "fade_duration_s": 0.5
                })
            
            # Main level
            dynamics["gain_automation"].append({
                "at_second": time + 0.5,
                "gain_db": stem["gain_db"],
                "hold_duration_s": max(0.0, duration - 1.0)
            })
            
            # Fade out at end (before next stem)
            dynamics["gain_automation"].append({
                "at_second": time + max(0.0, duration - 0.5),
                "gain_db": stem["gain_db"] - 15,
                "fade_duration_s": min(0.5, duration / 2)
            })
            
            time += duration
        
        return dynamics
    
    def _mixing_strategy(self, beat_to_act: Dict[int, str]) -> str:
        """Return mixing philosophy notes."""
        return """
        Audio mixing strategy:
        
        1. VO is master: everything else serves dialogue
        2. Music swells UNDER key phrases, ducks AFTER
        3. SFX punctuates but never competes (always -6dB below VO)
        4. Sidechain ducking: VO triggers 1.7:1 compression on music (80ms attack, 350ms release)
        5. Planned rests duck the music bed; voiceover remains intact
        6. Music stem transitions: crossfade over 500ms (no cuts)
        7. Final loudness target: -14 LUFS stereo
        """
