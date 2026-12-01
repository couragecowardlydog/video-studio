# Proposal: recurring `graphic:cart_total_scenarios`

**Decision:** build_python `cart_total_scenarios`  
**Decided:** 2026-11-30 12:09  
**Need:** graphic 'cart_total_scenarios': Show three distinct ways an online cart total can rise, without implying which occurred nationally. (inputs: A cart total can rise if items are added, if the same items cost more, or if a pricier model is chosen. Use illustrative products without invented prices or quantities.)  
**Why not cheaper:** Neither reuse template fits: this is a qualitative explainer, not a map or a numeric comparison. The registry’s closest options are motion showcases that would need substantial reworking to show clear before-and-after carts. A simple Pillow template is cheaper than adapting those blocks or adding a package.

## Brief

Build a 1080×1920 graphic with three stacked before-and-after rows. Inputs: editable headline, row labels, and illustrative product icons. At 0–1s, show the headline “Three ways a cart total can rise” and the persistent footer “Illustrations only—not evidence of what happened nationally.” At 1–3s, reveal “Add an item”: a backpack cart gains a water bottle. At 3–5s, reveal “Same items cost more”: both carts show the same headphones, with a “Higher price” tag on the after side. At 5–7s, reveal “Choose a pricier model”: swap standard headphones for a premium model, labeled “Pricier model.” Hold all three rows through 9s. Use consistent Before/After labels and no dollar amounts, quantity labels, or implied scale. Follow the existing compare template’s typography and safe-area spacing, not its numeric comparison layout.

## What the scout checked

- **reuse:** map; compare
- **installed:** cryptography; mcp-types; urllib3; sniffio; annotated-types; attrs; mcp; hyperframes
- **registry:** three-orbiting-cards; camera-dolly-zoom; app-showcase; yt-logo-intro; streaming-text; curtain-reveal

## Requests

- run `20261130-120123-4f4e` beat 5: Show three distinct ways an online cart total can rise, without implying which occurred nationally. (inputs: A cart total can rise if items are added, if the same items cost more, or if a pricier model is chosen. Use illustrative products without invented prices 

Read shorts/graphics/generated/base.py and shorts/graphics/generated/compare.py first.
Add shorts/graphics/generated/cart_total_scenarios.py and tests/test_evolved_cart_total_scenarios.py.
