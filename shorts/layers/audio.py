"""Audio layer: music dynamics, SFX strategy, silence planning."""

from typing import Dict, List, Any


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
            "dynamics": self._build_dynamics(music_stems, len(beats)),
            "mixing_notes": self._mixing_strategy(beat_to_act)
        }
    
    def _create_music_stem(self, act_name: str, act_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create music bed specification for an act.
        
        Strategy:
        - Hook: sparse, curious (single string instrument or synth pad)
        - Setup: building (more layers added)
        - Conflict: intense, driving (drums, bass prominent)
        - Peak: climax (full mix + dramatic swell)
        - Resolution: calm, hopeful (stripped back, positive)
        """
        stems = {
            "hook": {
                "bpm": 60,
                "instruments": ["strings", "pad"],
                "intensity": 0.3,
                "gain_db": -20,
                "description": "Sparse, curious"
            },
            "setup": {
                "bpm": 80,
                "instruments": ["strings", "piano", "pad"],
                "intensity": 0.5,
                "gain_db": -15,
                "description": "Building tension"
            },
            "conflict": {
                "bpm": 120,
                "instruments": ["drums", "bass", "strings", "synth"],
                "intensity": 0.9,
                "gain_db": -8,
                "description": "Intense, driving"
            },
            "peak": {
                "bpm": 140,
                "instruments": ["drums", "bass", "strings", "brass", "synth"],
                "intensity": 1.0,
                "gain_db": -3,
                "swell_at_end": True,
                "description": "Climactic, full"
            },
            "resolution": {
                "bpm": 90,
                "instruments": ["strings", "piano", "pad"],
                "intensity": 0.6,
                "gain_db": -18,
                "description": "Calm, hopeful"
            },
            "cta": {
                "bpm": 60,
                "instruments": ["pad"],
                "intensity": 0.2,
                "gain_db": -24,
                "description": "Minimal, direct"
            }
        }
        return stems.get(act_name, stems["setup"])
    
    def _plan_sfx(self, beats: List[Dict[str, Any]], 
                 beat_to_act: Dict[int, str]) -> List[Dict[str, Any]]:
        """
        Plan SFX cues: whoosh, hit, riser, drop, impact.
        
        Strategy:
        - Whoosh: before transitions (before cut to new beat)
        - Impact: when stat/graphic appears (synchronized with visual reveal)
        - Riser: building tension in conflict
        - Drop: after peak (release)
        - Transition: between major acts
        """
        cues = []
        time = 0.0
        
        for beat_idx, beat in enumerate(beats):
            act_name = beat_to_act.get(beat_idx, "conflict")
            beat_kind = beat.get("kind", "text")
            duration = 2.5  # Approximate
            
            # Whoosh before most beats (transition)
            if beat_idx > 0:
                cues.append({
                    "beat_index": beat_idx,
                    "at_second": time - 0.1,
                    "type": "whoosh",
                    "duration_ms": 300,
                    "gain_db": -11,
                    "purpose": "transition"
                })
            
            # Impact when stat appears
            if beat_kind == "stat":
                cues.append({
                    "beat_index": beat_idx,
                    "at_second": time + 0.5,  # After VO says number
                    "type": "impact",
                    "duration_ms": 200,
                    "gain_db": -14,
                    "purpose": "emphasize_stat"
                })
            
            # Riser during conflict (building)
            if act_name == "conflict" and beat_idx % 3 == 0:
                cues.append({
                    "beat_index": beat_idx,
                    "at_second": time,
                    "type": "riser",
                    "duration_ms": 1500,
                    "gain_db": -11,
                    "purpose": "tension_build"
                })
            
            # Drop after peak
            if act_name == "peak" and beat_idx < len(beats) - 1:
                cues.append({
                    "beat_index": beat_idx + 1,
                    "at_second": time + duration,
                    "type": "drop",
                    "duration_ms": 300,
                    "gain_db": -9,
                    "purpose": "peak_release"
                })
            
            time += duration
        
        return cues
    
    def _build_dynamics(self, music_stems: Dict[str, Any], 
                       num_beats: int) -> Dict[str, List[Dict[str, Any]]]:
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
        for act_name, stem in music_stems.items():
            if act_name == "cta":
                continue
            duration = {
                "hook": 2.5,
                "setup": 3.5,
                "conflict": 8.0,
                "peak": 2.0,
                "resolution": 3.0
            }.get(act_name, 2.5)
            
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
                "hold_duration_s": duration - 1.0
            })
            
            # Fade out at end (before next stem)
            if duration < 20:
                dynamics["gain_automation"].append({
                    "at_second": time + duration - 0.5,
                    "gain_db": stem["gain_db"] - 15,
                    "fade_duration_s": 0.5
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
        5. No dead air: ambience fills silence (subtle hum, -24dB)
        6. Music stem transitions: crossfade over 500ms (no cuts)
        7. Final loudness target: -14 LUFS stereo
        """
