# Proposal: recurring `graphic:shopping_cart_comparison`

**Decision:** build_web `shopping_cart_comparison`  
**Decided:** 2026-11-28 15:39  
**Need:** graphic 'shopping_cart_comparison': Show how fewer gifts can cost more, without conflating items with orders. (inputs: Example: two gifts at $20 each cost $40; one gift costs $50. Cue the two-gift cart on 'two twenty dollar gifts' and the one-gift cart on 'One fifty dollar gift'.)  
**Why not cheaper:** The existing compare template can contrast dollar totals, but it does not show the gift count inside each cart or reveal each cart on its narration cue. The registry’s split and wipe components are designed for before-and-after states, not two options that need to stay visible together. This is a small HTML/SVG build using the installed GSAP; no new package is needed.

## Brief

Build a 1080×1920 graphic with two stacked cart cards. Follow the existing compare template files for typography, spacing, and emphasis. Accept each cart’s gift count, unit price, and narration cue time; calculate the cart total. At 0:00, show the headline “Fewer gifts can cost more.” On “two twenty dollar gifts,” reveal the top cart with two gift icons and the label “2 gifts × $20 = $40.” Keep it visible. On “One fifty dollar gift,” reveal the bottom cart with one gift icon and the label “1 gift × $50 = $50.” Within half a second, emphasize the $50 total and show “1 fewer gift, $10 more.” Hold both carts through the end of the line. Label counts as gifts, never as orders.

## What the scout checked

- **reuse:** compare; map; counter
- **installed:** urllib3; attrs; hyperframes; gsap
- **registry:** comparison-split; week-in-merges; chatgpt-exchange; before-after-wipe

## Requests

- run `20261128-152301-6ef5` beat 6: Show how fewer gifts can cost more, without conflating items with orders. (inputs: Example: two gifts at $20 each cost $40; one gift costs $50. Cue the two-gift cart on 'two twenty dollar gifts' and the one-gift cart on 'One fifty dollar gift'.)

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/shopping_cart_comparison/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_shopping_cart_comparison.py asserting that after `generated.reload()` "shopping_cart_comparison" is in
  generated.TEMPLATES and `generated.TEMPLATES["shopping_cart_comparison"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

