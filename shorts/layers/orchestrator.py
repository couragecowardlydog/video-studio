"""Layer orchestrator: coordinates all 5 layers into unified timeline."""

import json
from typing import Dict, List, Any

from .narrative import NarrativeLayer
from .visual import VisualLayer
from .audio import AudioLayer
from .text import TextLayer
from .pacing import PacingLayer


class LayerOrchestrator:
    """
    Orchestrates all 5 layers (narrative, visual, audio, text, pacing) 
    into a unified, coordinated video specification.
    
    Each layer is built independently, then validated and merged into
    a single timeline that respects all constraints.
    """
    
    def __init__(self):
        self.narrative_layer = NarrativeLayer()
        self.visual_layer = VisualLayer()
        self.audio_layer = AudioLayer()
        self.text_layer = TextLayer()
        self.pacing_layer = PacingLayer()
        
        self.narrative_meta = {}
        self.visual_meta = {}
        self.audio_meta = {}
        self.text_meta = {}
        self.pacing_meta = {}
        
        self.unified_timeline = []
    
    def build_all_layers(self, beats: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Build all 5 layers from beats, validate, and return unified spec.
        
        Args:
            beats: List of beat dicts from story.json
            
        Returns:
            Complete creative brief with all layers coordinated
        """
        # Layer 1: Narrative (emotional arc)
        self.narrative_meta = self.narrative_layer.build_from_beats(beats)
        
        # Layer 2: Visual (composition, motion, color)
        self.visual_meta = self.visual_layer.build_from_beats(
            beats, self.narrative_meta
        )
        
        # Layer 3: Audio (music dynamics, SFX, silence)
        self.audio_meta = self.audio_layer.build_from_beats(
            beats, self.narrative_meta
        )
        
        # Layer 4: Text (captions, data cards, timing)
        self.text_meta = self.text_layer.build_from_beats(
            beats, self.narrative_meta
        )
        
        # Layer 5: Pacing (cut rhythm, emphasis)
        self.pacing_meta = self.pacing_layer.build_from_beats(
            beats, self.narrative_meta, self.visual_meta
        )
        
        # Validate layer coordination
        self._validate_layers()
        
        # Build unified timeline
        self.unified_timeline = self._merge_layers(beats)
        
        return {
            "narrative": self.narrative_meta,
            "visual": self.visual_meta,
            "audio": self.audio_meta,
            "text": self.text_meta,
            "pacing": self.pacing_meta,
            "unified_timeline": self.unified_timeline,
            "creative_brief": self._generate_creative_brief(beats)
        }
    
    def _validate_layers(self) -> List[str]:
        """
        Validate that all layers are coordinated.
        
        Returns list of issues (empty = all good).
        """
        issues = []
        
        # Check total duration consistency
        narrative_duration = self.narrative_meta.get("total_duration_target_s", 0)
        pacing_duration = self.pacing_meta.get("total_video_duration_s", 0)
        
        if abs(narrative_duration - pacing_duration) > 1.0:
            issues.append(
                f"Duration mismatch: narrative {narrative_duration}s vs pacing {pacing_duration}s"
            )
        
        # Check that silence moments don't overlap with music swells
        silence_moments = self.audio_meta.get("silence_moments", [])
        music_swells = [
            cue for cue in self.audio_meta.get("sfx_strategy", {}).get("cues", [])
            if cue.get("type") == "swell"
        ]
        
        for silence in silence_moments:
            for swell in music_swells:
                if abs(silence.get("at_second", 0) - swell.get("at_second", 0)) < 1.0:
                    issues.append(
                        f"Silence at {silence['at_second']}s conflicts with swell at {swell['at_second']}s"
                    )
        
        return issues
    
    def _merge_layers(self, beats: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Merge all layers into a single unified timeline.
        
        Returns list of events in chronological order:
        [
            {"at_second": 0.0, "type": "shot_start", ...},
            {"at_second": 0.5, "type": "caption", ...},
            {"at_second": 2.0, "type": "music_swell", ...},
            ...
        ]
        """
        events = []
        beat_to_act = self.narrative_meta.get("beat_to_act", {})
        shot_durations = self.pacing_meta.get("shot_durations", [])
        
        time = 0.0
        
        for beat_idx, beat in enumerate(beats):
            act_name = beat_to_act.get(beat_idx, "conflict")
            
            # Shot event
            shot_duration = next(
                (d["duration"] for d in shot_durations if d["beat_index"] == beat_idx),
                2.5
            )
            
            # Find visual composition
            visual_comp = next(
                (c for c in self.visual_meta.get("compositions", []) 
                 if c["beat_index"] == beat_idx),
                {}
            )
            
            # Add shot event
            events.append({
                "type": "shot",
                "at_second": time,
                "beat_index": beat_idx,
                "act": act_name,
                "shot_type": visual_comp.get("shot_type", "cutaway"),
                "motion": visual_comp.get("motion", "static"),
                "color_grade": visual_comp.get("color_grade", {}),
                "duration": shot_duration
            })
            
            # Add caption (if any)
            caption = next(
                (c for c in self.text_meta.get("captions", [])
                 if c["beat_index"] == beat_idx),
                None
            )
            if caption:
                events.append({
                    "type": "caption",
                    "at_second": time + caption["at_second"],
                    "beat_index": beat_idx,
                    "text": caption["text"],
                    "animation": caption["animation"],
                    "duration": caption["duration"]
                })
            
            # Add data card (if any)
            data_card = next(
                (c for c in self.text_meta.get("data_cards", [])
                 if c["beat_index"] == beat_idx),
                None
            )
            if data_card:
                events.append({
                    "type": "data_card",
                    "at_second": time + data_card["at_second"],
                    "beat_index": beat_idx,
                    "primary": data_card["primary"],
                    "secondary": data_card["secondary"],
                    "animation": data_card["animation"],
                    "color": data_card["color"],
                    "duration": data_card["duration"]
                })
            
            # Add lower third (if any)
            lower_third = next(
                (lt for lt in self.text_meta.get("lower_thirds", [])
                 if lt["beat_index"] == beat_idx),
                None
            )
            if lower_third:
                events.append({
                    "type": "lower_third",
                    "at_second": time + lower_third["at_second"],
                    "beat_index": beat_idx,
                    "text": lower_third["text"],
                    "subtext": lower_third["subtext"],
                    "duration": lower_third["duration"]
                })
            
            # Add SFX (if any)
            for sfx in self.audio_meta.get("sfx_strategy", {}).get("cues", []):
                if sfx.get("beat_index") == beat_idx:
                    events.append({
                        "type": "sfx",
                        "at_second": time + (sfx.get("at_second", 0) - time),
                        "beat_index": beat_idx,
                        "sfx_type": sfx.get("type"),
                        "duration_ms": sfx.get("duration_ms"),
                        "purpose": sfx.get("purpose")
                    })
            
            # Add emphasis (if any)
            for emph in self.pacing_meta.get("emphasis_moments", []):
                if emph.get("beat_index") == beat_idx:
                    events.append({
                        "type": "emphasis",
                        "at_second": time + 0.5,
                        "beat_index": beat_idx,
                        "effect": emph.get("type"),
                        "intensity": emph.get("intensity"),
                        "duration": emph.get("duration_s")
                    })
            
            time += shot_duration
        
        # Add music stem transitions
        for act_name, stem in self.audio_meta.get("music_stems", {}).items():
            # Approximate timing (this is simplified)
            events.append({
                "type": "music_stem",
                "act": act_name,
                "tempo_bpm": stem.get("bpm"),
                "instruments": stem.get("instruments"),
                "gain_db": stem.get("gain_db")
            })
        
        # Add silence moments
        for silence in self.audio_meta.get("silence_moments", []):
            events.append({
                "type": "silence",
                "at_second": silence.get("at_second"),
                "duration": silence.get("duration"),
                "reason": silence.get("reason")
            })
        
        # Sort by time
        return sorted(
            [e for e in events if "at_second" in e],
            key=lambda x: x["at_second"]
        )
    
    def _generate_creative_brief(self, beats: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Generate a human-readable creative brief summarizing all layers.
        
        This is for creative directors or editors to understand the vision.
        """
        beat_to_act = self.narrative_meta.get("beat_to_act", {})
        
        brief_text = "CREATIVE BRIEF\n"
        brief_text += "=" * 60 + "\n\n"
        
        brief_text += "NARRATIVE ARC:\n"
        for act_name, act_data in self.narrative_meta.get("acts", {}).items():
            if act_data.get("start_beat_index") is not None:
                brief_text += f"  {act_name.upper()}: "
                brief_text += f"Intensity {act_data['emotional_intensity']}, "
                brief_text += f"Tone: {act_data['tone']}\n"
        
        brief_text += "\nVISUAL STRATEGY:\n"
        brief_text += "  - Use shot types strategically (establishing, cutaway, insert, montage)\n"
        brief_text += "  - Hook: slow push-in; Conflict: fast cuts; Peak: hold\n"
        brief_text += "  - Color grade matches emotion: red=crisis, green=recovery, blue=neutral\n"
        
        brief_text += "\nAUDIO DESIGN:\n"
        brief_text += "  - Music changes per act (not flat bed)\n"
        brief_text += "  - Silence is powerful: use 2-3x for emphasis\n"
        brief_text += "  - SFX punctuates key moments (stats, transitions)\n"
        
        brief_text += "\nTEXT & GRAPHICS:\n"
        brief_text += "  - Captions appear 0.5s AFTER VO (not synchronous)\n"
        brief_text += "  - Data cards have animated counters, matched to context\n"
        brief_text += "  - Lower thirds persist 3-5s per section\n"
        
        brief_text += "\nPACING:\n"
        brief_text += f"  - Total duration: {self.pacing_meta.get('total_video_duration_s', 0):.1f}s\n"
        brief_text += "  - Hook/Peak: 1-2 cuts (slow); Conflict: 2-4 cuts (fast)\n"
        brief_text += "  - Emphasis moments: zoom on stats, hold on peak\n"
        
        return {"brief": brief_text}
    
    def save_to_story(self, story: Dict[str, Any]) -> Dict[str, Any]:
        """
        Augment a story.json with all layer metadata.
        
        Returns updated story dict ready for rendering.
        """
        story["layers"] = {
            "narrative": self.narrative_meta,
            "visual": self.visual_meta,
            "audio": self.audio_meta,
            "text": self.text_meta,
            "pacing": self.pacing_meta
        }
        story["unified_timeline"] = self.unified_timeline
        
        return story
