---
name: timeline
kind: graphic_template
lane: python
code: shorts/graphics/generated/timeline.py
use_when: the narration moves through a sequence of dates or times
inputs: 2-5 items with `when`, `label`; optional `highlight` (the step that matters), `cue`
---
# Timeline (dated steps)

A vertical timeline whose steps light up in order as the narrator reaches them.

## When to use
- "Announced Wednesday, storm Thursday, new date Saturday" - the order of events is the explanation.

## Pitfalls (learned)
- Use the weekday and date as reported; never compute a date the research does not state.
- Highlight the step the story turns on (usually the new or upcoming one), not the first.
