# Proposal: recurring `graphic:hypothetical_constituency_boundary`

**Decision:** build_web `hypothetical_constituency_boundary`  
**Decided:** 2026-11-30 13:20  
**Need:** graphic 'hypothetical_constituency_boundary': Show a fixed home pin while a constituency boundary moves, changing the contest; clearly label the map hypothetical. (inputs: Same address; different parliamentary constituency after a boundary redraw. No actual locations or boundaries.)  
**Why not cheaper:** The reuse maps are designed for real places or routes, and the seat grids cannot show a boundary crossing a fixed address. No registry block handles a changing map boundary. A simple SVG animated with installed GSAP is cheaper than adding a mapping package for invented geography.

## Brief

Build a 1080×1920 HTML/SVG graphic using the existing map template’s label and safe-area conventions, but replace its basemap with invented street lines and two color-coded regions. Inputs: one fixed home coordinate, two boundary paths with matching point counts, and fictional constituency labels A and B. Keep “HYPOTHETICAL MAP — NOT REAL BOUNDARIES” visible throughout. 0–2s: show “Before redraw,” with the home pin inside Constituency A and the caption “This address votes in Contest A.” 2–4s: animate the boundary and region fills together so the line passes the pin; keep the pin, streets, and camera still. 4–6s: show “After redraw” and hold on “Same address. Now votes in Contest B.” Label both regions directly so the change is clear without relying on color.

## What the scout checked

- **reuse:** illustrative_seat_share_grid; expanding_seat_grid; map; timeline; route_map
- **installed:** hyperframes; gsap
- **registry:** ios26-liquid-glass; beat-timeline; locked-nucleus-orbit; scramble-reveal; pendulum-swing; constellation-hub

## Requests

- run `20261130-124512-54cb` beat 8: Show a fixed home pin while a constituency boundary moves, changing the contest; clearly label the map hypothetical. (inputs: Same address; different parliamentary constituency after a boundary redraw. No actual locations or boundaries.)

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/hypothetical_constituency_boundary/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_hypothetical_constituency_boundary.py asserting that after `generated.reload()` "hypothetical_constituency_boundary" is in
  generated.TEMPLATES and `generated.TEMPLATES["hypothetical_constituency_boundary"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

