# Proposal: recurring `graphic:orders_versus_spending`

**Decision:** build_web `orders_versus_spending`  
**Decided:** 2026-11-30 12:12  
**Need:** graphic 'orders_versus_spending': Make the incompatible measures and the one-order-to-many-items distinction legible. (inputs: Salesforce: about 5% more U.S. online orders; Adobe: 11.1% higher spending. Different datasets; one order can contain several items. Neither figure establishes item counts, same-goods price changes, or savings.)  
**Why not cheaper:** The counter template can land one number, but the compare template and Chart Story would make two percentages that measure different things look directly comparable. No registry block handles both the separate source figures and the one-order-to-many-items explanation. The installed web tools are enough; no new package is needed.

## Brief

Build a 1080×1920 HTML/GSAP graphic. Use the existing counter template as the pattern for large numerals and reveal timing, but skip the count-up. Inputs: source, value, and metric label for each figure, plus a caveat. 0–2s: reveal a Salesforce card reading “About 5% more U.S. online orders.” 2–4s: reveal a separate Adobe card reading “11.1% higher spending,” with “Different datasets · Different measures” visible between the cards. Use no shared axis, proportional bars, or percentage-point difference. 4–6s: show one order receipt branching to several item icons, labeled “One order can contain several items.” Keep the illustration unnumbered so it doesn’t imply a measured basket size. 6–9s: hold both figures and the illustration with the takeaway “Neither figure tells us how many items were bought, whether the same goods cost more, or whether shoppers saved money.”

## What the scout checked

- **reuse:** map; counter; compare; timeline
- **installed:** urllib3; griffelib; huggingface_hub; hyperframes; gsap
- **registry:** yt-screen-warp; constellation-hub; chart-story; hw-write-title

## Requests

- run `20261130-120123-4f4e` beat 7: Make the incompatible measures and the one-order-to-many-items distinction legible. (inputs: Salesforce: about 5% more U.S. online orders; Adobe: 11.1% higher spending. Different datasets; one order can contain several items. Neither figure establishes item count

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/orders_versus_spending/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_orders_versus_spending.py asserting that after `generated.reload()` "orders_versus_spending" is in
  generated.TEMPLATES and `generated.TEMPLATES["orders_versus_spending"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

