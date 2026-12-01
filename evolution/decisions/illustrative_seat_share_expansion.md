# Proposal: recurring `graphic:illustrative_seat_share_expansion`

**Decision:** reuse `expanding_seat_grid`  
**Decided:** 2026-11-30 13:20  
**Need:** graphic 'illustrative_seat_share_expansion': Continue the preceding grid, adding seats to the bloc and chamber while holding the share constant. (inputs: 20 of 100 becomes 30 of 150; both equal 20%. Illustration, not actual Lok Sabha seats.)  
**Why not cheaper:** The higher-scoring illustrative_seat_share_grid caps the chamber at 100 seats. expanding_seat_grid supports both snapshots: the totals are increasing multiples of ten, neither exceeds 150, and both shares are exactly 20%.

## Brief

Use the existing expanding_seat_grid template with snapshots in order: {"value":20,"total":100} and {"value":30,"total":150}. Match the preceding illustrative_seat_share_grid’s colors, spacing, and seat style. From 0–1s, hold the opening 100-seat grid with 20 seats highlighted and label it ‘20 of 100 · 20%.’ From 1–2s, keep the original seats in place and add 50 seats, 10 in the bloc color. From 2–3s, hold ‘30 of 150 · 20%.’ Keep the 20% label steady through the expansion and show ‘Illustration — not actual Lok Sabha seat counts’ throughout.

## What the scout checked

- **reuse:** illustrative_seat_share_grid; expanding_seat_grid; approval_steps
- **installed:** hyperframes; gsap
- **registry:** share-sheet-carousel; panel-reveal; match-cut; cut-the-curve
