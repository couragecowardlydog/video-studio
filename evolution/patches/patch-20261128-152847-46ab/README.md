# patch-20261128-152847-46ab: failed

**Proposal:** `evolution/decisions/signed_change_stat_card.md`  
**Summary:** I need to check the Python fallback templates before adding the signed-change card. The fallback must accept the example without inventing a spending percentage or putting unlike measures on a shared scale.  
**Root cause:** The web registry validates each example against its Python fallback as well as the web template. The supplied files show that contract, but not which registered fallback can preserve the three statements as text.  
**Risk:** low  
**Cost:** $0.0773

