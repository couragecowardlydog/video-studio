# Proposal: recurring `graphic:expanding_seat_grid`

**Decision:** build_web `expanding_seat_grid`  
**Decided:** 2026-11-30 13:17  
**Need:** graphic 'expanding_seat_grid': Open with a highlighted bloc gaining seats while its share stays fixed; label it as an illustration, not actual Lok Sabha seats. (inputs: 20 of 100 seats expands to 30 of 150; 20% in both cases.)  
**Why not cheaper:** The compare template can show the counts but not how the highlighted bloc grows with the grid. The registry blocks animate transitions or media layouts, not a seat grid that keeps existing tiles in place. CSS Grid and the installed GSAP are enough; no new package is needed.

## Brief

Inputs: 20 highlighted of 100 seats, expanding to 30 of 150. Keep “Illustration — not actual Lok Sabha seats” visible throughout. At 0–1s, show a 10-column by 10-row grid with the left two columns highlighted, labeled “20 of 100 seats,” and a fixed “20% share” badge. At 1–2.5s, reveal five new rows below the existing grid without moving the original tiles. Highlight two seats in each new row and update the count to “30 of 150 seats” as the reveal finishes; keep the 20% badge unchanged. At 2.5–4s, hold on “10 more seats. Same 20% share.” Reserve space for all 15 rows so the labels stay put in the 1080×1920 frame. Copy the scene setup and GSAP timeline conventions from an existing HyperFrames web scene in the project; no source file paths were provided.

## What the scout checked

- **reuse:** compare; approval_steps
- **installed:** charset-normalizer; hyperframes; gsap
- **registry:** transitions-grid; grid-pixelate-wipe; dynamic-grid; us-map-hex; mk-placeholder-grid; grid-card-assemble

## Requests

- run `20261130-124512-54cb` beat 0: Open with a highlighted bloc gaining seats while its share stays fixed; label it as an illustration, not actual Lok Sabha seats. (inputs: 20 of 100 seats expands to 30 of 150; 20% in both cases.)

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/expanding_seat_grid/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_expanding_seat_grid.py asserting that after `generated.reload()` "expanding_seat_grid" is in
  generated.TEMPLATES and `generated.TEMPLATES["expanding_seat_grid"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

