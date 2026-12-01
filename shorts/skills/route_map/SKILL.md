---
name: route_map
kind: graphic_template
lane: web (HyperFrames HTML/GSAP)
code: shorts/graphics/web/templates/route_map/
fallback: map
use_when: the story follows a researched path between real places and the movement itself matters
inputs: 2-8 items with `place`; unlabelled items are waypoints; `route` drive|walk
---
# Route map (animated, web lane)

The camera eases in, the route draws itself along real roads with a glowing head, pins drop with a bounce
on the places the narrator names, and the key stop pulses. `prepare.py` does the groundwork in Python
(geocoding, OSRM routing, tiles, projection); the browser only animates. Renders are offline and cached
by content hash under media/web/.

## When to use
- Parades, marches, convoys, flight paths, pursuits, evacuation routes - when *how it moves* matters.
- A single location: use `map`.

## Pitfalls (learned)
- The line follows roads between consecutive items: list the real turns as unlabelled waypoints, from
  the research, or the line cuts corners through the wrong streets.
- Needs node + shorts/graphics/web/node_modules; without them it falls back to `map` automatically.
- Repeating GSAP tweens need `immediateRender: false` or the first frame flashes the end state.
