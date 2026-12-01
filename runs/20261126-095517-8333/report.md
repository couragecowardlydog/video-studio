# Studio run 20261126-095517-8333

**Status:** rejected_script: script.lint=1
**Cost:** $0.1504 over 10 AI calls  
**Topic:** How to tell if a Black Friday deal is actually a discount | **Archetype:** explainer v1 (champion)  
**Angle:** A sale tag can tell you how far the price fell from the number on the sticker, but not whether buying now beats waiting.  
**Video:** -  
**Story:** -

## Writing

| draft | weighted | lint | unsupported |
|---|---|---|---|
| 1 | 6.43 | 1 | 0 |
| 2 | 7.07 | 1 | 0 |
| 3 | 7.24 | 1 | 0 |

Final scores: hook 6, clarity 9, emotional_arc 6, value 8, novelty 4, factuality 9, pacing 6, cta 7

Critic: The revision is clearer: the FTC claim is properly scoped, and the ending gives viewers a usable rule. But the opening still spends two beats on one idea, and the disputed study doesn't make this repeat feel fresh. Show one real price chart and let viewers make the call.

Writers' room: **stalemate** after 2 revision(s)
- round 1 (gain +0.64), angle: A sale tag shows a comparison, not a prediction: use the exact model’s price history to judge whether to buy or wait.
  - critic hold n2: The silent title fixes the repeated setup, but it appears after the hook. The first spoken sentence still needs to tell a cold viewer this is about Black Friday.
- round 2 (gain +0.17), angle: A sale tag compares prices; checking the exact model’s history helps judge today’s offer, but cannot predict whether waiting will pay off.
  - critic concede lint1: Keep spoken audio on the title beat to satisfy the renderer; it doesn't have to repeat the on-screen question.
  - critic hold n2: The revision fixes the promise, but naming Black Friday on the following beat doesn't help the first two seconds. The hook still needs to identify the occasion and give viewers a reason to stop.
  - critic concede n4: The conditional now correctly limits the FTC guidance to comparisons with the seller's former price.
  - critic concede n5: Moving shipping and fees into their own beat lets the ending focus on the buy-or-wait decision.

## Host

**Maya Chen** — News & explainers for Signal & Story  
Cold-viewer retell: The script says some Black Friday deals may not be real discounts, so shoppers should check the exact item’s recent price history and compare total costs before buying.

## Research

### Short-form explainer

**A crossed-out price tells you the gap from the sticker—not whether today is the best time to buy.** A November 2026 study of 351 products featured on Amazon’s Black Friday and Cyber Monday deal pages in 2024 and 2025 found that 29.1% cost the same or more during the sale than their lowest price in the previous 30 days. Looking back 90 days, 57.3% were no cheaper than an earlier low. The study covered selected Amazon deals, not every retailer or product. ([groundworkcollaborative.org](https://groundworkcollaborative.org/work/amazon/?utm_source=openai))

Amazon disputes the findings. It says the sample was too small and flawed, and says its own review found 98% of the products were at or below their prior 30-day price. That disagreement is a reminder: a deal badge—or a study of a limited sample—doesn’t settle whether a specific item is a bargain. ([aboutamazon.com](https://www.aboutamazon.com/news/company-news/amazon-deal-event-pricing?utm_source=openai))

**A practical rule:** check the exact model’s price history and compare its current price at other sellers, including shipping and fees. The FTC says a former-price comparison should be based on a genuine price the item was offered at regularly—not a fictitious inflated price. And history can show what an item cost before, but not whether it will get cheaper later. ([govinfo.gov](https://www.govinfo.gov/app/details/CFR-2026-title16-vol1/CFR-2026-title16-vol1-part233?utm_source=openai))

**Why it matters:** Black Friday is November 27, 2026, but the sale tag alone can’t answer the shopper’s real question: *Does buying now beat waiting?* A price history can help judge today’s offer; it cannot guarantee tomorrow’s price.
- [Deal or Decoy? Amazon’s Deceptive Discounts - Groundwork Collaborative](https://groundworkcollaborative.org/work/amazon/)
- [Amazon’s deal-event pricing: correcting the record](https://www.aboutamazon.com/news/company-news/amazon-deal-event-pricing)
- [16 CFR 233 - GUIDES AGAINST DECEPTIVE PRICING](https://www.govinfo.gov/app/details/CFR-2026-title16-vol1/CFR-2026-title16-vol1-part233)

## Gates

| gate | result | value | threshold |
|---|---|---|---|
| script.lint | FAIL | 1 | 0 |
| script.words | PASS | 150 | [28, 266] |
| script.critic_score | PASS | 7.24 | 7.0 |
| script.blockers | PASS | 0 | 0 |
| script.factuality | PASS | 0 | 0 |
| script.cold_viewer | PASS | "The script says some Black Friday deals may not be real discounts, so shoppers should check the exact item\u2019s recent price history and compare total costs before buying." | "plain retell + clear hook + resolved ending" |
| script.moderation | PASS | [] | [] |

## Spans

| span | status | seconds | cost $ | calls |
|---|---|---|---|---|
| stage.scout | ok | 1.156 | 0.0000 | 0 |
| agent.showrunner | ok | 5.14 | 0.0065 | 1 |
| stage.showrunner | ok | 5.14 | 0.0065 | 1 |
| stage.research | ok | 25.256 | 0.0438 | 1 |
| agent.writer | ok | 22.124 | 0.0119 | 1 |
| agent.critic | ok | 11.569 | 0.0163 | 1 |
| agent.writer | ok | 25.911 | 0.0167 | 1 |
| agent.critic | ok | 10.886 | 0.0196 | 1 |
| agent.writer | ok | 22.112 | 0.0149 | 1 |
| agent.critic | ok | 12.301 | 0.0205 | 1 |
| stage.writing | ok | 104.908 | 0.0999 | 6 |
| agent.cold_viewer | ok | 2.839 | 0.0001 | 1 |
| stage.script_qa | ok | 4.261 | 0.0001 | 2 |
| run | error | 140.725 | 0.1504 | 10 |

## Notes

- showrunner risk: The exact topic was recently covered, so skip this repeat.
- showrunner risk: The headlines don't establish any specific product's price history or guarantee a lower price after the holidays.
