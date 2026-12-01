# Proposal: recurring `graphic:illustrative_seat_share_grid`

**Decision:** build_web `illustrative_seat_share_grid`  
**Decided:** 2026-11-30 13:19  
**Need:** graphic 'illustrative_seat_share_grid': Reveal the hypothetical bloc and total in sync with the narration; keep the illustration disclaimer visible. (inputs: 20 seats in a 100-seat chamber = 20%; not actual Lok Sabha seats.)  
**Why not cheaper:** The existing seat grid requires two increasing snapshots, but this graphic needs one fixed 100-seat chamber. The registry grids are transitions or backgrounds, not data graphics; adapting them would still require building the seat mapping, labels, and narration cues. A CSS grid with the installed GSAP is enough, with no new dependency.

## Brief

Build a 1080×1920 HyperFrames template with inputs for bloc seats (20), total seats (100), and narration cue times for the bloc, total, and share. Compute the percentage from the counts. Use the existing expanding_seat_grid template files as the reference for seat styling and vertical layout, but omit the expansion. From the first frame through the last, keep “Hypothetical illustration — not actual Lok Sabha seats” visible. On “20 seats” (e.g., 0.5s), reveal exactly 20 accent tiles in two rows. On “out of 100” (e.g., 1.5s), reveal the other 80 in neutral gray to complete the 10×10 grid. On “20 percent” (e.g., 2.5s), show “20 of 100 seats = 20%” and hold the finished graphic. Use the actual narration markers in production.

## What the scout checked

- **reuse:** expanding_seat_grid; approval_steps; timeline
- **installed:** hyperframes; gsap
- **registry:** transitions-grid; share-sheet-carousel; ui-3d-reveal; grid-pixelate-wipe; dynamic-grid; ascii-trail-reveal

## Requests

- run `20261130-124512-54cb` beat 4: Reveal the hypothetical bloc and total in sync with the narration; keep the illustration disclaimer visible. (inputs: 20 seats in a 100-seat chamber = 20%; not actual Lok Sabha seats.)

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/illustrative_seat_share_grid/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_illustrative_seat_share_grid.py asserting that after `generated.reload()` "illustrative_seat_share_grid" is in
  generated.TEMPLATES and `generated.TEMPLATES["illustrative_seat_share_grid"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

