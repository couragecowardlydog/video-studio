# patch-20261128-155049-be3c: failed

**Proposal:** `evolution/decisions/opposing_change_card.md`  
**Summary:** I need to check the existing counter and compare templates before writing the card and its offline registration test.  
**Root cause:** The card is not registered yet. The web wrapper validates every spec against its Python fallback, so the fallback's field requirements determine whether the signed −1% example will pass validation.  
**Risk:** medium  
**Cost:** $0.0643

