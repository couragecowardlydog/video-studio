"""Text & Graphics layer: captions, data cards, lower thirds, timing."""

from typing import Dict, List, Any


class TextLayer:
    """Builds text and graphics strategy."""
    
    def build_from_beats(self, beats: List[Dict[str, Any]], 
                        narrative_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Build text and graphics specification.
        
        Args:
            beats: List of beat dicts
            narrative_metadata: Output from NarrativeLayer
            
        Returns:
            Text layer metadata with captions, data cards, timing
        """
        beat_to_act = narrative_metadata.get("beat_to_act", {})
        
        captions = self._plan_captions(beats)
        data_cards = self._plan_data_cards(beats, beat_to_act)
        lower_thirds = self._plan_lower_thirds(beats)
        
        return {
            "captions": captions,
            "data_cards": data_cards,
            "lower_thirds": lower_thirds,
            "timing_strategy": self._timing_philosophy(),
            "hierarchy": self._information_hierarchy()
        }
    
    def _plan_captions(self, beats: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Plan on-screen captions from beats.
        
        Strategy:
        - Display text AFTER VO says it (0.5s delay)
        - Fade out 0.5s AFTER VO ends
        - Max 7 words per line, max 2 lines
        - Font: bold, sans-serif, high contrast, 20-30pt
        """
        captions = []
        time = 0.0
        
        for beat_idx, beat in enumerate(beats):
            beat_kind = beat.get("kind", "text")
            vo = beat.get("vo", "")
            text = beat.get("text", "")
            
            # Only display caption for key beat kinds
            if beat_kind in ("hook", "title", "text", "headline", "end"):
                if text:
                    # Estimate VO duration (roughly 150ms per word)
                    vo_duration = max(1.5, len(vo.split()) * 0.15)
                    
                    captions.append({
                        "beat_index": beat_idx,
                        "at_second": time + 0.5,  # Offset from VO start
                        "text": text,
                        "max_lines": 2,
                        "max_words_per_line": 7,
                        "font": "bold_sans_serif",
                        "font_size_pt": 24,
                        "color": "white",
                        "background_alpha": 0.3,
                        "animation": "fade_in_200ms",
                        "duration": vo_duration,
                        "exit_animation": "fade_out_200ms"
                    })
            
            time += vo_duration if beat_kind in ("hook", "title", "text", "headline", "end") else 2.5
        
        return captions
    
    def _plan_data_cards(self, beats: List[Dict[str, Any]], 
                        beat_to_act: Dict[int, str]) -> List[Dict[str, Any]]:
        """
        Plan data visualization cards for stat beats.
        
        Strategy:
        - Appear on stat beats only
        - Format: Big number + small label + unit
        - Animation: counter (count up), bar chart, or reveal
        - Duration: 2-3s (time to read + absorb)
        - Color: based on context (red=crisis, green=recovery, blue=neutral)
        """
        cards = []
        time = 0.0
        
        for beat_idx, beat in enumerate(beats):
            if beat.get("kind") != "stat":
                time += 2.5
                continue
            
            act_name = beat_to_act.get(beat_idx, "conflict")
            value = beat.get("value", "")
            label = beat.get("label", "")
            
            if value:
                # Determine color based on context
                color = self._determine_card_color(beat, act_name)
                
                # Choose animation based on value type
                animation = self._choose_card_animation(value)
                
                cards.append({
                    "beat_index": beat_idx,
                    "at_second": time + 0.5,  # After VO says it
                    "primary": value,
                    "secondary": label,
                    "tertiary": beat.get("source", ""),
                    "animation": animation,
                    "color": color,
                    "font_size_primary_pt": 56,
                    "font_size_secondary_pt": 24,
                    "font_size_tertiary_pt": 14,
                    "duration": 3.0,
                    "entrance_animation": "scale_in_300ms",
                    "exit_animation": "fade_out_200ms",
                    "has_counter": "%" in value or "M" in value or "B" in value
                })
            
            time += 2.5
        
        return cards
    
    def _plan_lower_thirds(self, beats: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Plan lower third graphics (persistent ID, source attribution).
        
        Strategy:
        - Company/topic name at start and change with each major section
        - Format: "COMPANY | Metric" or "COMPANY | Source"
        - Stays for 3-5s, then transitions
        - Color: brand color if available, else neutral
        """
        lower_thirds = []
        time = 0.0
        current_source = ""
        
        for beat_idx, beat in enumerate(beats):
            beat_kind = beat.get("kind", "text")
            source = beat.get("source", "")
            
            # Change lower third when source changes
            if source and source != current_source:
                lower_thirds.append({
                    "beat_index": beat_idx,
                    "at_second": time,
                    "text": source,
                    "subtext": beat.get("date", ""),
                    "animation": "slide_in_left_300ms",
                    "exit_animation": "slide_out_left_300ms",
                    "duration": 4.0,
                    "font_size_primary_pt": 20,
                    "font_size_secondary_pt": 14,
                    "color": "white",
                    "background_color": "rgba(0,0,0,0.6)"
                })
                current_source = source
            
            time += 2.5
        
        return lower_thirds
    
    def _determine_card_color(self, beat: Dict[str, Any], act_name: str) -> str:
        """
        Determine data card color based on context and emotion.
        
        Strategy:
        - Red: crisis, negative numbers, losses
        - Green: growth, recovery, positive
        - Blue: neutral, informational
        - Orange: warning, caution
        """
        vo = beat.get("vo", "").lower()
        value_str = beat.get("value", "").lower()
        
        # Crisis/negative
        if any(word in vo for word in ["crash", "fall", "loss", "down", "failed", "risk"]):
            return "red"
        if "-" in value_str or "down" in value_str:
            return "red"
        
        # Positive/growth
        if any(word in vo for word in ["growth", "rise", "up", "recovery", "gain"]):
            return "green"
        if "+" in value_str or "up" in value_str:
            return "green"
        
        # Neutral/informational
        return "blue"
    
    def _choose_card_animation(self, value: str) -> str:
        """
        Choose animation based on value type.
        
        Strategy:
        - Numbers: counter_up (count from 0 to value)
        - Percentages: bar_chart_grow
        - Complex: static_reveal
        """
        if "%" in value:
            return "bar_chart_grow_2s"
        elif any(c.isdigit() for c in value):
            return "counter_up_2s"
        else:
            return "static_reveal_1s"
    
    def _timing_philosophy(self) -> Dict[str, str]:
        """Return text timing strategy notes."""
        return {
            "general": "Text appears AFTER VO says it (0.5s offset), not synchronous",
            "captions": "Display only on key beats (hook, title, headline, end)",
            "data_cards": "Counter animation matches VO duration; show value as it's mentioned",
            "lower_thirds": "Change when source changes; stay 3-5s per card",
            "exit": "All text fades out cleanly; no abrupt disappearance",
            "readability": "Legible at 1080p 30fps; sufficient contrast for all backgrounds"
        }
    
    def _information_hierarchy(self) -> Dict[str, Any]:
        """Return information hierarchy for visual emphasis."""
        return {
            "level_1_primary": {
                "content": "Main stat or key message",
                "font_size_pt": 48,
                "color": "white",
                "position": "center",
                "emphasis": "highest"
            },
            "level_2_secondary": {
                "content": "Context, label, or explanation",
                "font_size_pt": 24,
                "color": "white_80",
                "position": "sub_center",
                "emphasis": "medium"
            },
            "level_3_tertiary": {
                "content": "Source, date, attribution",
                "font_size_pt": 14,
                "color": "gray",
                "position": "bottom_right",
                "emphasis": "low"
            }
        }
