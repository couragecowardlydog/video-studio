"""Narrative layer: emotional arc, story structure, pacing strategy."""

import json
from typing import Dict, List, Any
from dataclasses import dataclass, asdict

from ..design import section_for
from ..timeline import beat_seconds


@dataclass
class Act:
    """One narrative section with timing and emotional metadata."""
    name: str
    start_beat_index: int
    end_beat_index: int
    duration_target_s: float
    emotional_intensity: float  # 0.0 to 1.0
    pacing_bpm: int  # beats per minute for cutting rhythm
    cuts_per_second: float  # visual cut frequency
    tone: str  # "shocking", "curious", "urgent", "intense", "hopeful"
    context: str = ""  # brief description


class NarrativeLayer:
    """Builds section-aware narrative metadata from editorial purposes."""
    
    ACT_TEMPLATE = {
        "hook": {
            "emotional_intensity": 0.9,
            "pacing_bpm": 60,
            "cuts_per_second": 1.0,
            "tone": "shocking"
        },
        "context": {
            "emotional_intensity": 0.5,
            "pacing_bpm": 80,
            "cuts_per_second": 1.2,
            "tone": "curious"
        },
        "evidence": {
            "emotional_intensity": 0.8,
            "pacing_bpm": 120,
            "cuts_per_second": 1.8,
            "tone": "urgent"
        },
        "rehook": {
            "emotional_intensity": 0.75,
            "pacing_bpm": 110,
            "cuts_per_second": 1.4,
            "tone": "curious"
        },
        "turn": {
            "emotional_intensity": 1.0,
            "pacing_bpm": 140,
            "cuts_per_second": 1.0,
            "tone": "intense"
        },
        "payoff": {
            "emotional_intensity": 0.6,
            "pacing_bpm": 100,
            "cuts_per_second": 1.2,
            "tone": "hopeful"
        },
        "ending": {
            "emotional_intensity": 0.3,
            "pacing_bpm": 60,
            "cuts_per_second": 0.5,
            "tone": "direct"
        }
    }
    
    def __init__(self):
        self.acts: Dict[str, Act] = {}
        self.beat_to_act: Dict[int, str] = {}  # beat_index -> act_name
    
    def build_from_beats(self, beats: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze beats and build narrative structure.
        
        Args:
            beats: List of beat dicts from story.json
            
        Returns:
            Narrative metadata dict with act breakdown, pacing, emotional arc
        """
        if not beats:
            return self._empty_narrative()
        
        sections = [section_for(beat=b, index=i, total=len(beats)) for i, b in enumerate(beats)]
        durations = [self._duration(b) for b in beats]
        acts = {}
        beat_to_act = {i: section for i, section in enumerate(sections)}
        elapsed = 0.0
        for i, (beat, section, duration) in enumerate(zip(beats, sections, durations)):
            style = self.ACT_TEMPLATE.get(section, self.ACT_TEMPLATE["evidence"])
            if section not in acts:
                acts[section] = Act(
                    name=section,
                    start_beat_index=i,
                    end_beat_index=i,
                    duration_target_s=0.0,
                    emotional_intensity=style["emotional_intensity"],
                    pacing_bpm=style["pacing_bpm"],
                    cuts_per_second=style["cuts_per_second"],
                    tone=style["tone"],
                    context=f"{section} section",
                )
            act = acts[section]
            act.start_beat_index = min(act.start_beat_index, i)
            act.end_beat_index = i
            act.duration_target_s += duration
            elapsed += duration
        
        self.acts = acts
        self.beat_to_act = beat_to_act
        
        return {
            "acts": {k: asdict(v) for k, v in acts.items()},
            "beat_to_act": beat_to_act,
            "total_duration_target_s": elapsed,
            "emotional_arc": self._build_arc(acts),
            "silence_moments": self._plan_silence(sections, durations),
        }

    @staticmethod
    def _duration(beat):
        return max(0.5, beat_seconds(beat))
    
    def _build_arc(self, acts: Dict[str, Act]) -> Dict[str, float]:
        """Return emotional intensity over time."""
        return {
            name: float(act.emotional_intensity)
            for name, act in acts.items()
        }
    
    def _plan_silence(self, sections: List[str], durations: List[float]) -> List[Dict]:
        """
        Identify moments where silence would be powerful.
        
        Add short rests immediately before the turn and payoff sections.
        
        Returns list of {at_second: float, duration: float, reason: str}
        """
        elapsed = 0.0
        silences = []
        seen = set()
        for beat_index, (section, duration) in enumerate(zip(sections, durations)):
            if section == "turn" and "turn" not in seen:
                silences.append({"at_second": max(0.0, elapsed - 0.35), "duration": 0.35,
                                 "reason": "before_turn", "beat_index": beat_index, "offset_s": -0.35})
                seen.add("turn")
            elif section == "payoff" and "payoff" not in seen:
                silences.append({"at_second": max(0.0, elapsed - 0.25), "duration": 0.25,
                                 "reason": "before_payoff", "beat_index": beat_index, "offset_s": -0.25})
                seen.add("payoff")
            elapsed += duration
        return silences
    
    def get_act_for_beat(self, beat_index: int) -> str:
        """Return section name for a given beat index."""
        return self.beat_to_act.get(beat_index, "evidence")
    
    def _empty_narrative(self) -> Dict[str, Any]:
        """Return default narrative when no beats."""
        return {
            "acts": {},
            "beat_to_act": {},
            "total_duration_target_s": 0.0,
            "emotional_arc": {},
            "silence_moments": []
        }
