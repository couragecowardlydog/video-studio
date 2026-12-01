---
name: hypothetical_constituency_boundary
kind: graphic_template
code: shorts/graphics/web/templates/hypothetical_constituency_boundary/
use_when: Explain a parliamentary boundary redraw without real addresses, geography or constituency names. Supply two items in before/after order, with fictional constituency labels and contest names in display. Keep value at 1 for each item for the fallback (one address, not vote totals). Optional custom geometry: home [x,y] on the first item and boundary [[x,y],...] on both items, in a 936x760 panel. Use the same strictly increasing y coordinates from 0 to 760 on both paths, x from 275 to 661, and a home y from 230 to 620. The before path must be to the right of the after path at every vertex and the paths must straddle the home at its y coordinate. Otherwise the graphic uses its built-in fictional geometry.
inputs: 2-2 items with label, display
---
# hypothetical_constituency_boundary

An explicitly hypothetical map shows a constituency boundary moving across a fixed home pin, putting the same address in a different contest.

## Pitfalls (learned)
