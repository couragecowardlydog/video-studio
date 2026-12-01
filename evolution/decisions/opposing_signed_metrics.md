# Proposal: recurring `graphic:opposing_signed_metrics`

**Decision:** build_web `opposing_signed_metrics`  
**Decided:** 2026-11-28 15:52  
**Need:** graphic 'opposing_signed_metrics': Animate sales and orders moving in opposite directions without misleading shared bars. (inputs: U.S. online Black Friday 2025: sales +3%, orders −1%. Source: Retail Dive, citing Salesforce. Cue at 'sales rose three percent' and 'orders fell one percent'.)  
**Why not cheaper:** The compare template emphasizes relative magnitude, and counter handles only one figure. No registry block is close: decline-chart implies a time trend, and number-wheel only animates digits. The installed HyperFrames and GSAP can handle two cue-synced reveals without a new dependency.

## Brief

Build a 1080×1920 HyperFrames template with a header, “U.S. online Black Friday 2025,” and two stacked, independently labeled rows: Sales +3% and Orders −1%. Accept labels, signed values, source text, and two narration cue timestamps as inputs. At 0:00, show the header, row labels, and source. On “sales rose three percent,” reveal +3% as an up arrow slides upward and settles over about 0.35 seconds. On “orders fell one percent,” reveal −1% as a down arrow slides downward and settles over the same duration. Hold both results through the end. Use equal-size arrows and equal travel: the motion shows direction, not magnitude. Keep the signs visible and avoid bars, axes, and trend lines. Credit “Source: Retail Dive, citing Salesforce.” Copy the safe-area and typography patterns from the existing compare template and the cue-timing pattern from counter.

## What the scout checked

- **reuse:** compare; counter
- **installed:** future; attrs; hyperframes; gsap
- **registry:** sdf-iris; x-post; inline-highlight; number-wheel; decline-chart; constellation-hub

## Requests

- run `20261128-152301-6ef5` beat 7: Animate sales and orders moving in opposite directions without misleading shared bars. (inputs: U.S. online Black Friday 2025: sales +3%, orders −1%. Source: Retail Dive, citing Salesforce. Cue at 'sales rose three percent' and 'orders fell one percent'.)

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/opposing_signed_metrics/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_opposing_signed_metrics.py asserting that after `generated.reload()` "opposing_signed_metrics" is in
  generated.TEMPLATES and `generated.TEMPLATES["opposing_signed_metrics"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

