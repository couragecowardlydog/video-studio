"""Pacing & Emphasis layer: cut rhythm, shot duration, temporal pacing."""

from typing import Dict, List, Any


class PacingLayer:
    """Builds temporal pacing and cut rhythm strategy."""
    
    def build_from_beats(self, beats: List[Dict[str, Any]], 
                        narrative_metadata: Dict[str, Any],
                        visual_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Build pacing and emphasis strategy.
        
        Args:
            beats: List of beat dicts
            narrative_metadata: Output from NarrativeLayer
            visual_metadata: Output from VisualLayer
            
        Returns:
            Pacing metadata with cut rhythm, shot durations, emphasis
        """
        beat_to_act = narrative_metadata.get("beat_to_act", {})
        acts = narrative_metadata.get("acts", {})
        compositions = visual_metadata.get("compositions", [])
        
        # Plan shot durations based on act intensity
        shot_durations = self._plan_shot_durations(beats, beat_to_act, acts)
        
        # Plan cut pacing: fast in conflict, slow in hook/resolution
        cut_pacing = self._plan_cut_pacing(beats, beat_to_act)
        
        # Plan emphasis: zoom, pan, holds
        emphasis_moments = self._plan_emphasis(beats, beat_to_act)
        
        return {
            "shot_durations": shot_durations,
            "cut_pacing": cut_pacing,
            "emphasis_moments": emphasis_moments,
            "temporal_curve": self._build_temporal_curve(shot_durations, beat_to_act),
            "total_video_duration_s": sum(d["duration"] for d in shot_durations)
        }
    
    def _plan_shot_durations(self, beats: List[Dict[str, Any]], 
                            beat_to_act: Dict[int, str],
                            acts: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Plan how long each shot should hold.
        
        Strategy:
        - Hook: 2-3s (slow, let it land)
        - Setup: 2-3s per beat
        - Conflict: 1-2s per beat (faster)
        - Peak: 2-3s (hold on the moment)
        - Resolution: 2-3s per beat
        - CTA: 1-2s (direct)
        """
        durations = []
        
        for beat_idx, beat in enumerate(beats):
            act_name = beat_to_act.get(beat_idx, "conflict")
            
            # Base duration by act
            base_durations = {
                "hook": 2.5,
                "setup": 2.5,
                "conflict": 1.5,
                "peak": 2.5,
                "resolution": 2.5,
                "cta": 2.0
            }
            
            duration = base_durations.get(act_name, 2.0)
            
            # Adjust based on beat kind
            if beat.get("kind") in ("stat", "headline"):
                duration += 0.5  # Stats need extra time to absorb
            
            durations.append({
                "beat_index": beat_idx,
                "act": act_name,
                "duration": duration,
                "reasoning": f"{act_name}_pacing"
            })
        
        return durations
    
    def _plan_cut_pacing(self, beats: List[Dict[str, Any]], 
                        beat_to_act: Dict[int, str]) -> List[Dict[str, Any]]:
        """
        Plan cut frequency and rhythm.
        
        Strategy:
        - Hook: 1 cut (slow, deliberate)
        - Setup: 1-2 cuts (let audience orient)
        - Conflict: 2-4 cuts (faster, shorter holds)
        - Peak: 1 cut (hold, don't cut away)
        - Resolution: 1-2 cuts (slower again)
        - CTA: 1 static shot
        """
        pacing = []
        time = 0.0
        
        for beat_idx, beat in enumerate(beats):
            act_name = beat_to_act.get(beat_idx, "conflict")
            
            # Determine cut strategy
            cut_strategies = {
                "hook": {"cuts_in_act": 1, "avg_hold_s": 2.5, "tempo": "slow"},
                "setup": {"cuts_in_act": 1.5, "avg_hold_s": 2.5, "tempo": "medium"},
                "conflict": {"cuts_in_act": 3, "avg_hold_s": 1.0, "tempo": "fast"},
                "peak": {"cuts_in_act": 1, "avg_hold_s": 2.5, "tempo": "slow"},
                "resolution": {"cuts_in_act": 1.5, "avg_hold_s": 2.5, "tempo": "medium"},
                "cta": {"cuts_in_act": 1, "avg_hold_s": 2.0, "tempo": "slow"}
            }
            
            strategy = cut_strategies.get(act_name, cut_strategies["conflict"])
            
            pacing.append({
                "beat_index": beat_idx,
                "at_second": time,
                "act": act_name,
                "tempo": strategy["tempo"],
                "avg_hold_duration": strategy["avg_hold_s"],
                "motion_strategy": self._motion_per_act(act_name)
            })
            
            time += 2.5  # Approximate
        
        return pacing
    
    def _plan_emphasis(self, beats: List[Dict[str, Any]], 
                      beat_to_act: Dict[int, str]) -> List[Dict[str, Any]]:
        """
        Plan moments of visual emphasis (zoom, hold, slow-mo).
        
        Strategy:
        - Hook: zoom in slowly (draw attention)
        - Conflict stats: fast zoom or pan (emphasis)
        - Peak: hold (let it sink in)
        - Resolution: slow pull-back (breath out)
        """
        emphasis = []
        
        for beat_idx, beat in enumerate(beats):
            act_name = beat_to_act.get(beat_idx, "conflict")
            beat_kind = beat.get("kind", "text")
            
            # Add emphasis for key moments
            if beat_kind == "stat" and act_name in ("conflict", "peak"):
                emphasis.append({
                    "beat_index": beat_idx,
                    "type": "zoom_in",
                    "intensity": 0.9 if act_name == "peak" else 0.7,
                    "duration_s": 1.0,
                    "timing": "coincides_with_graphic_reveal"
                })
            
            if beat_kind == "hook":
                emphasis.append({
                    "beat_index": beat_idx,
                    "type": "slow_push_in",
                    "intensity": 0.6,
                    "duration_s": 2.5,
                    "timing": "over_whole_shot"
                })
            
            if act_name == "peak":
                emphasis.append({
                    "beat_index": beat_idx,
                    "type": "hold",
                    "intensity": 1.0,
                    "duration_s": 1.5,
                    "timing": "at_climax"
                })
        
        return emphasis
    
    def _motion_per_act(self, act_name: str) -> Dict[str, str]:
        """Return motion strategy for each act."""
        strategies = {
            "hook": "slow_push_in",
            "setup": "static_or_slow_pan",
            "conflict": "cuts_and_zooms",
            "peak": "hold",
            "resolution": "slow_pullback",
            "cta": "static"
        }
        return {"strategy": strategies.get(act_name, "static")}
    
    def _build_temporal_curve(self, shot_durations: List[Dict[str, Any]], 
                             beat_to_act: Dict[int, str]) -> Dict[str, Any]:
        """
        Build a curve showing energy over time.
        
        Returns timeline of energy levels for pacing decisions.
        """
        curve = []
        time = 0.0
        
        energy_levels = {
            "hook": 0.9,
            "setup": 0.5,
            "conflict": 0.8,
            "peak": 1.0,
            "resolution": 0.6,
            "cta": 0.3
        }
        
        for idx, shot in enumerate(shot_durations):
            act_name = shot["act"]
            energy = energy_levels.get(act_name, 0.5)
            
            curve.append({
                "at_second": time,
                "beat_index": idx,
                "act": act_name,
                "energy_level": energy,
                "shot_duration": shot["duration"]
            })
            
            time += shot["duration"]
        
        return {"energy_curve": curve}
