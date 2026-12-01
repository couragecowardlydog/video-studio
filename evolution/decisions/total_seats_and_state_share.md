# Proposal: recurring `graphic:total_seats_and_state_share`

**Decision:** build_web `total_seats_and_state_share`  
**Decided:** 2026-11-30 13:25  
**Need:** graphic 'total_seats_and_state_share': Distinguish the size of the House from a state's share, revealing the two questions as spoken. (inputs: Two labels: “Total seats” and “State’s share”. No invented values.)  
**Why not cheaper:** The existing seat grids and comparison template require numbers, and the registry’s only block is a phone share sheet. Two text reveals are straightforward with the installed HyperFrames and GSAP tools; no new package is needed.

## Brief

Build a 1080×1920 template with two fixed rows and two narration cue times. Before the first cue, keep both labels hidden. As the narrator asks about the size of the House, reveal “Total seats” in the top row with a short fade and lift. As the narrator asks about a state’s share, reveal “State’s share” in the second row without moving or hiding the first. Hold both labels through the end of the beat. Use matching type sizes and generous separation; omit counts, percentages, grids, and proportional marks. Copy the cue wiring from illustrative_seat_share_grid and use caption-editorial-emphasis as a typography reference.

## What the scout checked

- **reuse:** illustrative_seat_share_grid; expanding_seat_grid; approval_steps; hypothetical_constituency_boundary; compare
- **installed:** hyperframes; gsap
- **registry:** share-sheet-carousel; text-state-swap; state-chip-rail; settings-toggle-flow; input-feedback; caption-editorial-emphasis

## Requests

- run `20261130-124512-54cb` beat 3: Distinguish the size of the House from a state's share, revealing the two questions as spoken. (inputs: Two labels: “Total seats” and “State’s share”. No invented values.)

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/total_seats_and_state_share/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_total_seats_and_state_share.py asserting that after `generated.reload()` "total_seats_and_state_share" is in
  generated.TEMPLATES and `generated.TEMPLATES["total_seats_and_state_share"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

