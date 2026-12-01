---
name: map
kind: graphic_template
lane: python
code: shorts/graphics/generated/map.py
use_when: the narrator says where it happens, or follows a researched route between named places
inputs: 1-8 items with `place` (geocodable text); optional `label`, `cue`; `route` drive|walk|straight|none
---
# Map (OpenStreetMap locator)

Drops a pin on each labelled place on a real, desaturated OSM base; `route` drive/walk traces real roads
through every item in order. Places are geocoded (Nominatim) and never guessed; if OSM is unreachable the
map falls back to a schematic, so a render never fails on the network.

## When to use
- The viewer needs to know *where*: the first time a place is named, a "where is this" question, or a
  distance that matters ("two blocks from the stadium").
- For a path whose movement itself is the story, prefer `route_map` (animated, web lane).

## Pitfalls (learned)
- Write places the way a geocoder finds them: "Herald Square, New York"; corners as
  "Central Park West and West 77th Street, New York". A bare "77th street" geocodes to the wrong city.
- Use `route` drive/walk only for a route the research actually describes, listing its turns as
  unlabelled items; otherwise the line takes the shortest road, which is *not* the real route.
- "straight" is a dashed connector, not a route - never narrate it as the path taken.
- Every labelled place must be named in the vo or the research `places`.
