---
name: illustrative_seat_share_grid
kind: graphic_template
code: shorts/graphics/web/templates/illustrative_seat_share_grid/
use_when: Use for hypothetical seat shares, not actual Lok Sabha counts. Supply two items in order: bloc seats and total seats, with whole-number values satisfying 1 <= bloc <= total <= 100. Use cue on each item and share_cue on the total item for the spoken markers. Optional at and share_at values give fallback seconds into the beat when markers are unavailable. Give each item a label and a display string for the compare fallback.
inputs: 2-2 items with label, value, display
---
# illustrative_seat_share_grid

Reveal a hypothetical bloc, the rest of its fixed chamber, and the computed seat share on three narration cues. Keep the Lok Sabha illustration disclaimer visible throughout.

## Pitfalls (learned)
