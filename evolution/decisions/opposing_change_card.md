# Proposal: recurring `graphic:opposing_change_card`

**Decision:** build_web `opposing_change_card`  
**Decided:** 2026-11-28 15:50  
**Need:** graphic 'opposing_change_card': Animate signed changes in sales and orders in opposite directions. (inputs: Black Friday 2025, U.S. online, Salesforce separate dataset: sales +3% at 'sales rose three percent'; orders −1% at 'orders fell one percent'. Source: Retail Dive, citing Salesforce.)  
**Why not cheaper:** The counter handles one headline number, and compare is built for magnitude comparisons, not two different metrics revealed on separate narration cues. No registry block is close enough to save work. Installed HyperFrames and GSAP cover the motion without adding a dependency.

## Brief

Build a 1080×1920 HTML/GSAP card with inputs for event, market, dataset label, two signed percentages, two narration cue timestamps, and source credit. Copy the counter template’s numeral styling and the compare template’s spacing and source-footer patterns; write a new cue-driven timeline. In the opening second, show ‘Black Friday 2025’, ‘U.S. online’, and ‘Salesforce · separate dataset’, with Sales and Orders labeled in two rows and aligned to the same zero reference. At ‘sales rose three percent’, grow the Sales bar right from zero and reveal +3% over 0.4 seconds. At ‘orders fell one percent’, grow the Orders bar left and reveal −1% over 0.4 seconds, leaving Sales visible. Use the same scale so the Sales bar is three times as long, and make direction clear through placement and signs, not color alone. Hold both results for at least one second after the second reveal, with ‘Source: Retail Dive, citing Salesforce’ visible throughout.

## What the scout checked

- **reuse:** counter; compare
- **installed:** future; griffelib; hyperframes; gsap
- **registry:** spotlight-card; x-post; x-follow-card; reddit-post; sdf-iris; spotify-card

## Requests

- run `20261128-152301-6ef5` beat 7: Animate signed changes in sales and orders in opposite directions. (inputs: Black Friday 2025, U.S. online, Salesforce separate dataset: sales +3% at 'sales rose three percent'; orders −1% at 'orders fell one percent'. Source: Retail Dive, citing Salesforce.)

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/opposing_change_card/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_opposing_change_card.py asserting that after `generated.reload()` "opposing_change_card" is in
  generated.TEMPLATES and `generated.TEMPLATES["opposing_change_card"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

