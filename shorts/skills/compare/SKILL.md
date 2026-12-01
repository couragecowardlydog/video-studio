---
name: compare
kind: graphic_template
lane: python
code: shorts/graphics/generated/compare.py
use_when: the narrator sets two to four numbers of the same unit against each other
inputs: 2-4 items with `label`, `value` (number), `display` (as spoken); optional `highlight`, `note` (source)
---
# Compare (growing bars)

Horizontal bars grow to each value; the highlighted bar is in the accent colour.

## When to use
- "X is nearly double Y", a forecast against a limit, before vs after, us vs them - same unit only.

## Pitfalls (learned)
- `display` must be the figure exactly as the vo says it ("65 mph"); numbers not in the vo or the
  dossier are rejected by the director's truth check.
- Mixed units (mph vs km/h, $ vs %) make the bars lie - convert in the research, not on screen.
- Put the source in `note`: viewers trust a sourced comparison.
