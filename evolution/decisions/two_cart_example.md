# Proposal: recurring `graphic:two_cart_example`

**Decision:** build_web `two_cart_example`  
**Decided:** 2026-11-28 15:51  
**Need:** graphic 'two_cart_example': Show why a higher total can mean fewer items, with each cart appearing on its spoken example. (inputs: Example: two $20 gifts cost $40; one $50 gift costs $50. Cue the first cart at 'two twenty dollar gifts' and the second at 'One fifty dollar gift'.)  
**Why not cheaper:** The compare template can contrast $40 and $50, but it doesn't show the item counts or reveal each cart on its spoken cue. No registry block is available, and the installed HyperFrames and GSAP tools are enough for two timed reveals without adding a package.

## Brief

Build a 1080×1920 HyperFrames/GSAP template with two cart cards stacked vertically for mobile readability. Inputs: quantity, unit price, and narration cue timestamp for each cart; compute the totals from quantity × unit price. Before the first cue, show neither cart. At “two twenty dollar gifts,” reveal the top cart with two gift icons, “2 × $20,” and a bold “$40 total.” Hold it on screen. At “One fifty dollar gift,” reveal the bottom cart with one gift icon, “1 × $50,” and a bold “$50 total.” Once the second reveal settles, show “$10 more, one fewer gift” and hold both cards through the end of the beat. Keep each reveal to about 0.2 seconds, starting at its cue. Copy the existing compare template’s typography, spacing, and safe-area conventions, and follow the studio’s existing HyperFrames/GSAP template pattern for cue timing.

## What the scout checked

- **reuse:** compare; map; counter
- **installed:** charset-normalizer; hyperframes; gsap

## Requests

- run `20261128-152301-6ef5` beat 6: Show why a higher total can mean fewer items, with each cart appearing on its spoken example. (inputs: Example: two $20 gifts cost $40; one $50 gift costs $50. Cue the first cart at 'two twenty dollar gifts' and the second at 'One fifty dollar gift'.)

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/two_cart_example/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_two_cart_example.py asserting that after `generated.reload()` "two_cart_example" is in
  generated.TEMPLATES and `generated.TEMPLATES["two_cart_example"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

