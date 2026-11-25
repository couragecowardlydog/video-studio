"""Narrative layer: emotional arc, story structure, pacing strategy."""

import json
from typing import Dict, List, Any
from dataclasses import dataclass, asdict


@dataclass
class Act:
    """One narrative act (hook, setup, conflict, peak, resolution, cta)."""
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
    """Builds the emotional arc and pacing strategy for a story."""
    
    ACT_TEMPLATE = {
        "hook": {
            "duration_target_s": 2.5,
            "emotional_intensity": 0.9,
            "pacing_bpm": 60,
            "cuts_per_second": 1.0,
            "tone": "shocking"
        },
        "setup": {
            "duration_target_s": 3.5,
            "emotional_intensity": 0.5,
            "pacing_bpm": 80,
            "cuts_per_second": 1.2,
            "tone": "curious"
        },
        "conflict": {
            "duration_target_s": 8.0,
            "emotional_intensity": 0.8,
            "pacing_bpm": 120,
            "cuts_per_second": 1.8,
            "tone": "urgent"
        },
        "peak": {
            "duration_target_s": 2.0,
            "emotional_intensity": 1.0,
            "pacing_bpm": 140,
            "cuts_per_second": 1.0,
            "tone": "intense"
        },
        "resolution": {
            "duration_target_s": 3.0,
            "emotional_intensity": 0.6,
            "pacing_bpm": 100,
            "cuts_per_second": 1.2,
            "tone": "hopeful"
        },
        "cta": {
            "duration_target_s": 2.0,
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
        
        # Classify beats into acts
        beat_kinds = [b.get("kind", "text") for b in beats]
        act_sequence = self._classify_beats(beat_kinds, len(beats))
        
        # Build acts with timing
        current_time = 0.0
        acts = {}
        beat_to_act = {}
        
        for act_name, beat_indices in act_sequence.items():
            if not beat_indices:
                continue
            start_idx = beat_indices[0]
            end_idx = beat_indices[-1]
            duration = self.ACT_TEMPLATE[act_name]["duration_target_s"]
            
            acts[act_name] = Act(
                name=act_name,
                start_beat_index=start_idx,
                end_beat_index=end_idx,
                duration_target_s=duration,
                emotional_intensity=self.ACT_TEMPLATE[act_name]["emotional_intensity"],
                pacing_bpm=self.ACT_TEMPLATE[act_name]["pacing_bpm"],
                cuts_per_second=self.ACT_TEMPLATE[act_name]["cuts_per_second"],
                tone=self.ACT_TEMPLATE[act_name]["tone"],
                context=f"Beats {start_idx}-{end_idx}"
            )
            
            for idx in beat_indices:
                beat_to_act[idx] = act_name
            
            current_time += duration
        
        self.acts = acts
        self.beat_to_act = beat_to_act
        
        return {
            "acts": {k: asdict(v) for k, v in acts.items()},
            "beat_to_act": beat_to_act,
            "total_duration_target_s": current_time,
            "emotional_arc": self._build_arc(acts),
            "silence_moments": self._plan_silence(act_sequence, beats),
        }
    
    def _classify_beats(self, beat_kinds: List[str], total: int) -> Dict[str, List[int]]:
        """
        Map beats to narrative acts.
        
        Strategy:
        - hook: first beat (kind=='hook')
        - setup: beats 1-2 (title, early context)
        - conflict: middle beats with detail/stats
        - peak: highest intensity moment (usually last stat or headline)
        - resolution: beat before end
        - cta: last beat (kind=='end')
        """
        sequence = {
            "hook": [],
            "setup": [],
            "conflict": [],
            "peak": [],
            "resolution": [],
            "cta": []
        }
        
        if total == 0:
            return sequence
        
        # Hook is first beat
        sequence["hook"].append(0)
        
        # CTA is last beat
        sequence["cta"].append(total - 1)
        
        # Distribute middle beats
        middle = list(range(1, total - 1))
        if not middle:
            # Only hook + cta
            sequence["setup"].append(0) if total > 1 else None
            return sequence
        
        # Setup: first 20% of middle beats
        setup_count = max(1, len(middle) // 5)
        sequence["setup"] = middle[:setup_count]
        
        # Conflict: next 60% of middle beats
        conflict_start = setup_count
        conflict_end = setup_count + max(2, int(len(middle) * 0.6))
        sequence["conflict"] = middle[conflict_start:conflict_end]
        
        # Peak: 1 beat
        if conflict_end < len(middle):
            sequence["peak"].append(middle[conflict_end])
            conflict_end += 1
        
        # Resolution: remaining beats before CTA
        sequence["resolution"] = middle[conflict_end:]
        
        return sequence
    
    def _build_arc(self, acts: Dict[str, Act]) -> Dict[str, float]:
        """Return emotional intensity over time."""
        return {
            name: float(act.emotional_intensity)
            for name, act in acts.items()
            if name != "cta"
        }
    
    def _plan_silence(self, act_sequence: Dict[str, List[int]], beats: List[Dict]) -> List[Dict]:
        """
        Identify moments where silence would be powerful.
        
        Strategy:
        - After hook (1-2s to let it land)
        - Before peak moment
        - After peak (dramatic pause)
        
        Returns list of {at_second: float, duration: float, reason: str}
        """
        silences = []
        time = 0.0
        
        for act_name in ["hook", "setup", "conflict", "peak", "resolution"]:
            duration = self.ACT_TEMPLATE[act_name]["duration_target_s"]
            
            if act_name == "hook":
                silences.append({
                    "at_second": time + 2.0,
                    "duration": 0.5,
                    "reason": "hook_landing"
                })
            elif act_name == "peak":
                silences.append({
                    "at_second": time + duration - 0.5,
                    "duration": 1.0,
                    "reason": "peak_emphasis"
                })
            
            time += duration
        
        return silences
    
    def get_act_for_beat(self, beat_index: int) -> str:
        """Return act name for a given beat index."""
        return self.beat_to_act.get(beat_index, "conflict")
    
    def _empty_narrative(self) -> Dict[str, Any]:
        """Return default narrative when no beats."""
        return {
            "acts": {},
            "beat_to_act": {},
            "total_duration_target_s": 20.0,
            "emotional_arc": {},
            "silence_moments": []
        }
