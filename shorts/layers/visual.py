"""Visual layer: shot composition, motion, montage strategy."""

from typing import Dict, List, Any
from dataclasses import dataclass

from ..timeline import beat_seconds


@dataclass
class ShotComposition:
    """Visual shot specification."""
    beat_index: int
    shot_type: str  # "establishing", "cutaway", "insert", "motion_graphic", "montage"
    duration_s: float
    motion: str  # "static", "push_in", "zoom", "pan_left", "pan_right"
    motion_duration_s: float = 0.0
    color_grade: Dict[str, float] = None  # saturation, brightness, contrast
    primary_query: str = ""
    secondary_visuals: List[str] = None


class VisualLayer:
    """Builds visual composition strategy."""
    
    SHOT_TYPES = {
        "establishing": {
            "description": "Wide context shot",
            "duration_min": 2.0,
            "duration_max": 3.5,
            "motion": "slow_push_in",
            "montage": False
        },
        "cutaway": {
            "description": "Specific detail",
            "duration_min": 1.0,
            "duration_max": 2.0,
            "motion": "static",
            "montage": False
        },
        "insert": {
            "description": "Close-up detail",
            "duration_min": 0.5,
            "duration_max": 1.5,
            "motion": "zoom_in",
            "montage": False
        },
        "motion_graphic": {
            "description": "Animated data/chart",
            "duration_min": 1.0,
            "duration_max": 2.5,
            "motion": "animated_reveal",
            "montage": False
        },
        "montage": {
            "description": "Rapid-cut sequence",
            "duration_min": 2.0,
            "duration_max": 3.0,
            "motion": "cuts",
            "montage": True,
            "cuts_per_clip": 0.4  # 2-3 clips per second
        }
    }
    
    def __init__(self):
        self.compositions: List[ShotComposition] = []
    
    def build_from_beats(self, beats: List[Dict[str, Any]], 
                        narrative_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Build visual composition strategy.
        
        Args:
            beats: List of beat dicts
            narrative_metadata: Output from NarrativeLayer.build_from_beats()
            
        Returns:
            Visual layer metadata with shot types, motion, color grades
        """
        beat_to_act = narrative_metadata.get("beat_to_act", {})
        
        compositions = []
        for beat_idx, beat in enumerate(beats):
            act_name = beat_to_act.get(beat_idx, "conflict")
            
            # Determine shot type based on beat kind and act
            shot_type = self._choose_shot_type(beat.get("kind"), act_name, beat_idx, len(beats))
            
            # Build composition
            composition = {
                "beat_index": beat_idx,
                "shot_type": shot_type,
                "motion": self._choose_motion(shot_type),
                "color_grade": self._choose_color_grade(act_name),
                "duration_s": beat_seconds(beat),
                "primary_query": beat.get("queries", [""])[0] if beat.get("queries") else "",
                "secondary_visuals": self._secondary_visuals(beat),
                "composition_hierarchy": {
                    "primary": beat.get("queries", [""])[0] if beat.get("queries") else "",
                    "secondary": beat.get("queries", [""])[1] if len(beat.get("queries", [])) > 1 else "",
                    "tertiary": beat.get("queries", [""])[2] if len(beat.get("queries", [])) > 2 else ""
                }
            }
            compositions.append(composition)
        
        self.compositions = compositions
        
        return {
            "compositions": compositions,
            "shot_distribution": self._analyze_distribution(compositions),
            "rhythm": self._plan_visual_rhythm(compositions, beat_to_act)
        }
    
    def _choose_shot_type(self, beat_kind: str, act_name: str, beat_idx: int, total_beats: int) -> str:
        """
        Choose shot type based on beat kind and narrative act.
        
        Strategy:
        - Hook: establishing (wide, grab attention)
        - Setup: cutaway/insert (orient audience)
        - Conflict: montage or rapid inserts (build energy)
        - Peak: insert or slow hold (focus attention)
        - Resolution: establishing or cutaway (slow down)
        - CTA: static (direct eye contact effect)
        """
        if beat_kind == "hook":
            return "establishing"
        elif beat_kind in ("title", "text"):
            if act_name == "context":
                return "establishing"
            if act_name in ("rehook", "turn"):
                return "insert"
            if act_name == "payoff":
                return "establishing"
            return "cutaway"
        elif beat_kind == "stat":
            # Stats get motion graphics or inserts
            return "motion_graphic" if act_name in ("evidence", "turn", "payoff") else "insert"
        elif beat_kind == "headline":
            return "montage" if act_name == "evidence" else "cutaway"
        elif beat_kind in ("chart", "graphic"):
            return "motion_graphic"
        elif beat_kind == "end":
            return "establishing"
        else:
            if act_name in ("evidence", "turn"):
                return "montage" if beat_idx % 2 == 0 else "insert"
            else:
                return "cutaway"
    
    def _choose_motion(self, shot_type: str) -> str:
        """Return motion type for shot."""
        motion_map = {
            "establishing": "push_in_2s",
            "cutaway": "static",
            "insert": "zoom_in_1s",
            "motion_graphic": "animated_reveal",
            "montage": "cuts_0.3s_per_clip"
        }
        return motion_map.get(shot_type, "static")
    
    def _choose_color_grade(self, act_name: str) -> Dict[str, float]:
        """
        Choose color grading based on emotional tone.
        
        Strategy:
        - Hook/turn: high contrast
        - Evidence: neutral or slight desaturation
        - Payoff: warm, slightly saturated
        - Context: neutral
        """
        grades = {
            "hook": {"saturation": 10, "brightness": 0, "contrast": 1.15},
            "context": {"saturation": 0, "brightness": 0, "contrast": 1.0},
            "evidence": {"saturation": -10, "brightness": 0, "contrast": 1.1},
            "rehook": {"saturation": 5, "brightness": 0, "contrast": 1.1},
            "turn": {"saturation": 15, "brightness": 2, "contrast": 1.2},
            "payoff": {"saturation": 10, "brightness": 5, "contrast": 1.05},
            "ending": {"saturation": 0, "brightness": 0, "contrast": 1.0}
        }
        return grades.get(act_name, {"saturation": 0, "brightness": 0, "contrast": 1.0})
    
    def _secondary_visuals(self, beat: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Return secondary visual layers (lower thirds, graphics, captions).
        
        Returns list of {layer_type, content, timing}
        """
        secondaries = []
        
        # Always add lower third/source if available
        if beat.get("source"):
            secondaries.append({
                "layer_type": "lower_third",
                "content": beat.get("source"),
                "tertiary": beat.get("date", ""),
                "entrance_delay": 0.5,
                "exit_delay": 0.5
            })
        
        # Add data visualization for stat beats
        if beat.get("kind") == "stat" and beat.get("value"):
            secondaries.append({
                "layer_type": "data_card",
                "primary": beat.get("value"),
                "secondary": beat.get("label", ""),
                "animation": "count_up",
                "entrance_delay": 0.5,
                "exit_delay": 0.5
            })
        
        return secondaries
    
    def _analyze_distribution(self, compositions: List[Dict]) -> Dict[str, Any]:
        """Analyze shot type distribution."""
        distribution = {}
        for comp in compositions:
            shot_type = comp["shot_type"]
            distribution[shot_type] = distribution.get(shot_type, 0) + 1
        return distribution
    
    def _plan_visual_rhythm(self, compositions: List[Dict], 
                           beat_to_act: Dict[int, str]) -> Dict[str, Any]:
        """
        Plan visual rhythm: when to cut, when to hold.
        
        Returns timeline of visual events.
        """
        rhythm = []
        time = 0.0
        
        for idx, comp in enumerate(compositions):
            act = beat_to_act.get(idx, "conflict")
            
            duration = comp.get("duration_s", 1.5)
            if comp["shot_type"] == "montage":
                sub_cuts = 6
            elif comp["shot_type"] == "establishing":
                sub_cuts = 1
            else:
                sub_cuts = 1
            
            rhythm.append({
                "at_beat": idx,
                "at_second": time,
                "shot_type": comp["shot_type"],
                "duration": duration,
                "motion": comp["motion"],
                "sub_cuts": sub_cuts,
                "emotional_intensity": {
                    "hook": 0.9,
                    "context": 0.5,
                    "evidence": 0.8,
                    "rehook": 0.75,
                    "turn": 1.0,
                    "payoff": 0.6,
                    "ending": 0.3
                }.get(act, 0.5)
            })
            
            time += duration
        
        return {"events": rhythm, "total_duration": time}
