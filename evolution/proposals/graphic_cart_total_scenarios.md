# Proposal: recurring `graphic:cart_total_scenarios`

**Occurrences:** 1 runs  
**Hypothesis:** The picture editor asked for a code-generated graphic no template draws. Build it as a new module in shorts/graphics/generated/: a @register'ed subclass of base.Template with name, purpose, use_when, item_fields, min_items/max_items, numeric and an example spec; draw it in setup()/draw(canvas, f), time each item with self.cue(item, default), set settled() and self.events. Reuse the flat spec (title, note, highlight, route, items of label/value/display/when/place/cue) so the director's schema needs no change. Add tests/test_evolved_<name>.py that builds the template from its example spec and draws a few frames offline (no network): it must fail before the module exists and pass after.

Read shorts/graphics/generated/base.py and shorts/graphics/generated/compare.py first.

## Requests

- run `20261130-120123-4f4e` beat 5: Show three distinct ways an online cart total can rise, without implying which occurred nationally. (inputs: A cart total can rise if items are added, if the same items cost more, or if a pricier model is chosen. Use illustrative products without invented prices 

## Next step

Implement the template, then `python -m unittest discover -s tests`.
