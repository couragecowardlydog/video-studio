# Proposal: recurring `graphic:opposing_change_card`

**Occurrences:** 1 runs  
**Hypothesis:** The picture editor asked for a code-generated graphic no template draws. Build it as a new module in shorts/graphics/generated/: a @register'ed subclass of base.Template with name, purpose, use_when, item_fields, min_items/max_items, numeric and an example spec; draw it in setup()/draw(canvas, f), time each item with self.cue(item, default), set settled() and self.events. Reuse the flat spec (title, note, highlight, route, items of label/value/display/when/place/cue) so the director's schema needs no change. Add tests/test_evolved_<name>.py that builds the template from its example spec and draws a few frames offline (no network): it must fail before the module exists and pass after.

Read shorts/graphics/generated/base.py and shorts/graphics/generated/compare.py first.

## Requests

- run `20261128-152301-6ef5` beat 7: Animate signed changes in sales and orders in opposite directions. (inputs: Black Friday 2025, U.S. online, Salesforce separate dataset: sales +3% at 'sales rose three percent'; orders −1% at 'orders fell one percent'. Source: Retail Dive, citing Salesforce.)

## Next step

Implement the template, then `python -m unittest discover -s tests`.
