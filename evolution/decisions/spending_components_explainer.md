# Proposal: recurring `graphic:spending_components_explainer`

**Decision:** build_web `spending_components_explainer`  
**Decided:** 2026-11-28 15:29  
**Need:** graphic 'spending_components_explainer': Show why a spending total alone cannot isolate quantity, prices or product mix. (inputs: A bigger total could mean more items, different prices, a different mix of products, or some combination. The dollar figure alone can't separate them.)  
**Why not cheaper:** The counter can show that spending rose, but it can't show three different baskets producing the same total. The character-walk block provides no useful comparison layout, and a new package would add overhead to a simple reveal that the installed GSAP can handle.

## Brief

Build a 1080×1920 HTML/GSAP graphic with editable baseline and scenario baskets (product label, quantity, and unit price) plus a closing caption. Calculate totals from those inputs. Use the studio's existing HyperFrames web-template scaffold and GSAP timing conventions. At 0–2s, show a baseline basket: 4 basic items × $2 = $8. At 2–3s, reveal the new total, $12, and ask “What changed?” At 3–6s, stack three labeled examples, one per second, with the $12 totals aligned: “More items” (6 basic × $2); “Higher price” (4 basic × $3); “Different mix” (2 basic × $2 + 2 premium × $4). Use distinct icons for basic and premium items. At 6–9s, keep all three examples visible and land on “The same total can come from quantity, prices, mix—or a combination.”

## What the scout checked

- **reuse:** map; counter
- **installed:** urllib3; hyperframes; gsap
- **registry:** lottie-character-walk

## Requests

- run `20261128-152306-ee10` beat 8: Show why a spending total alone cannot isolate quantity, prices or product mix. (inputs: A bigger total could mean more items, different prices, a different mix of products, or some combination. The dollar figure alone can't separate them.)

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/spending_components_explainer/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_spending_components_explainer.py asserting that after `generated.reload()` "spending_components_explainer" is in
  generated.TEMPLATES and `generated.TEMPLATES["spending_components_explainer"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

