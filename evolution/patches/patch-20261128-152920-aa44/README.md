# patch-20261128-152920-aa44: failed

**Proposal:** `evolution/decisions/spending_components_explainer.md`  
**Summary:** Add a transparent 1080×1920 HyperFrames template that shows an $8 baseline, reveals the $12 question at 2 seconds, stacks three baskets with aligned $12 totals at 3, 4, and 5 seconds, and holds the editable takeaway from 6 to 9 seconds. Totals are calculated from the basket inputs. The offline test covers discovery and example validation; lint and rendering have not been run.  
**Root cause:** The existing counter shows the change in spending but cannot compare different baskets that produce the same total.  
**Risk:** low  
**Cost:** $0.0951

- attempt 4: test_evolved_spending_components_explainer.py still fails with the fix; the full test suite fails with the fix

## Diff

```diff
--- /dev/null
+++ b/shorts/graphics/web/templates/spending_components_explainer/index.html
@@ -0,0 +1,103 @@
+<!doctype html>
+<html lang="en" data-composition-variables='[{"id":"data","type":"string","label":"Beat data (JSON)","default":"{}"}]'>
+<head>
+<meta charset="UTF-8" />
+<meta name="viewport" content="width=__W__, height=__H__" />
+<script src="assets/gsap.min.js"></script>
+<style>
+  html, body { margin: 0; width: __W__px; height: __H__px; overflow: hidden; background: transparent; }
+  #root, #layer { position: relative; width: 100%; height: 100%; }
+  #stage { position: absolute; top: 260px; left: 72px; right: 72px; color: #f8fbff;
+           font: 600 36px/1.2 'Helvetica Neue', Helvetica, Arial, sans-serif; }
+  .card { box-sizing: border-box; display: grid; grid-template-columns: minmax(0, 1fr) 244px;
+          align-items: center; gap: 18px; padding: 20px 28px; min-height: 148px;
+          background: #101d2c; border: 2px solid #36526d; border-radius: 24px; }
+  .card + .card { margin-top: 14px; }
+  .card.focus { border-color: #72e1cf; }
+  .label { font-size: 40px; font-weight: 800; overflow-wrap: anywhere; }
+  .line { display: flex; align-items: baseline; gap: 13px; color: #cddceb; margin-top: 5px;
+          font-size: 32px; overflow-wrap: anywhere; }
+  .icon { flex: 0 0 18px; height: 18px; margin-left: 3px; border-radius: 50%; background: #72e1cf; }
+  .icon.premium { background: #ffc672; border-radius: 2px; transform: rotate(45deg); }
+  .total { color: #72e1cf; text-align: right; font-size: 56px; font-weight: 800;
+           font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
+  #baseline .total { color: #f8fbff; }
+  #question { margin: 18px 0; min-height: 112px; border-color: #72e1cf; }
+  #title { font-size: 52px; }
+  #note { margin-top: 22px; padding: 24px 30px; border-radius: 22px;
+          background: #b8f4e9; color: #101d2c; font-size: 42px; font-weight: 800; }
+  .reveal { opacity: 0; }
+</style>
+</head>
+<body>
+<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-width="__W__" data-height="__H__">
+  <div id="layer" class="clip" data-start="0" data-duration="__DURATION__" data-track-index="0">
+    <div id="stage">
+      <div id="baseline"></div>
+      <div id="question" class="card reveal"><div id="title" class="label"></div><div id="new-total" class="total"></div></div>
+      <div id="scenarios"></div>
+      <div id="note" class="reveal"></div>
+    </div>
+  </div>
+</div>
+<script>
+  const D = __DURATION__;
+  const data = JSON.parse(window.__hyperframes.getVariables().data || "{}");
+  const items = data.items || [];
+  const unit = (Number(data.duration) || D) / 9;
+  const tl = gsap.timeline({ paused: true });
+  const byId = (id) => document.getElementById(id);
+  const cents = (price) => Math.round(Number(price) * 100);
+  const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 0 });
+  const money = (amount) => usd.format(amount / 100);
+  const total = (item) => (item.basket || []).reduce((sum, line) =>
+    sum + Number(line.quantity) * cents(line.unit_price), 0);
+
+  function add(parent, className, text) {
+    const el = document.createElement("div");
+    el.className = className;
+    el.textContent = text || "";
+    parent.appendChild(el);
+    return el;
+  }
+
+  function reveal(el, at) {
+    const start = Math.max(0, Math.min(at, D));
+    const span = Math.min(0.28 * unit, D - start);
+    if (span > 0) {
+      tl.fromTo(el, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: span, ease: "power2.out" }, start);
+    }
+  }
+
+  items.forEach((item, i) => {
+    const at = Number(item.at ?? (i === 0 ? 0 : i + 2) * unit);
+    const card = add(byId(i === 0 ? "baseline" : "scenarios"), "card" +
+      (i === data.highlight ? " focus" : "") + (at > 0 ? " reveal" : ""));
+    const copy = add(card, "copy");
+    add(copy, "label", item.label);
+    (item.basket || []).forEach((product, j) => {
+      const line = add(copy, "line");
+      if (j) add(line, "operator", "+");
+      const icon = add(line, product.icon === "premium" ? "icon premium" : "icon");
+      icon.setAttribute("aria-hidden", "true");
+      add(line, "formula", `${product.quantity} ${product.label} × ${money(cents(product.unit_price))}`);
+    });
+    add(card, "total", money(total(item)));
+    if (at > 0) reveal(card, at);
+  });
+
+  if (items[1]) {
+    byId("title").textContent = data.title || "";
+    byId("new-total").textContent = money(total(items[1]));
+    reveal(byId("question"), 2 * unit);
+  }
+  if (data.note) {
+    byId("note").textContent = data.note;
+    reveal(byId("note"), 6 * unit);
+  }
+  tl.set({}, {}, D);
+  window.__timelines = window.__timelines || {};
+  window.__timelines["main"] = tl;
+</script>
+</body>
+</html>
--- /dev/null
+++ b/shorts/graphics/web/templates/spending_components_explainer/prepare.py
@@ -0,0 +1,9 @@
+def prepare(tpl):
+    """Keep the explainer's reveal order and scale its nine-second pacing to the beat."""
+    return {
+        "data": {"items": [
+            {**item, "at": item.get("at", second * tpl.duration / 9)}
+            for item, second in zip(tpl.items, (0, 3, 4, 5))
+        ]},
+        "assets": {},
+    }
--- /dev/null
+++ b/shorts/graphics/web/templates/spending_components_explainer/template.json
@@ -0,0 +1,20 @@
+{
+  "purpose": "show how changes in quantity, unit prices, or product mix can produce the same spending total",
+  "use_when": "a spending total rose but does not identify what changed. Supply the baseline first, then the quantity, price, and mix examples, with matching scenario totals. Each basket line has a label, quantity, unit_price in dollars, and optional icon (basic or premium). Set note to the closing caption. Keep each item's value equal to its basket total for the Python compare fallback; the web graphic calculates totals from the basket lines.",
+  "item_fields": ["label", "basket", "value"],
+  "min_items": 4,
+  "max_items": 4,
+  "numeric": false,
+  "fallback": "compare",
+  "example": {
+    "title": "What changed?",
+    "note": "The same total can come from quantity, prices, mix—or a combination.",
+    "duration": 9,
+    "items": [
+      {"label": "Baseline basket", "value": 8, "basket": [{"label": "basic items", "quantity": 4, "unit_price": 2, "icon": "basic"}]},
+      {"label": "More items", "value": 12, "basket": [{"label": "basic items", "quantity": 6, "unit_price": 2, "icon": "basic"}]},
+      {"label": "Higher price", "value": 12, "basket": [{"label": "basic items", "quantity": 4, "unit_price": 3, "icon": "basic"}]},
+      {"label": "Different mix", "value": 12, "basket": [{"label": "basic items", "quantity": 2, "unit_price": 2, "icon": "basic"}, {"label": "premium items", "quantity": 2, "unit_price": 4, "icon": "premium"}]}
+    ]
+  }
+}
--- /dev/null
+++ b/tests/test_evolved_spending_components_explainer.py
@@ -0,0 +1,15 @@
+import unittest
+from unittest.mock import patch
+
+from shorts.graphics import generated
+from shorts.graphics.generated import web
+
+
+class SpendingComponentsExplainerTest(unittest.TestCase):
+    def test_discovery_and_example_validation(self):
+        generated.reload()
+        name = 'spending_components_explainer'
+        self.assertIn(name, generated.TEMPLATES)
+        template = generated.TEMPLATES[name]
+        with patch.object(web.web_render, 'available', return_value=False):
+            self.assertEqual(template.problems(template.example), [])
```
