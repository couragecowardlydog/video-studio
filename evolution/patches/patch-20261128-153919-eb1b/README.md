# patch-20261128-153919-eb1b: failed

**Proposal:** `evolution/decisions/shopping_cart_comparison.md`  
**Summary:** Add a reusable shopping-cart comparison that reveals each cart on its narration cue, keeps both carts visible, and shows why the smaller cart costs more. Add an offline registration and validation test. HyperFrames lint and the example render have not been run.  
**Root cause:** The existing compare template can contrast totals, but it does not depict the gifts inside each cart or reveal the two options independently on narration cues.  
**Risk:** low  
**Cost:** $0.0940

- attempt 4: the full test suite fails with the fix

## Diff

```diff
--- /dev/null
+++ b/shorts/graphics/web/templates/shopping_cart_comparison/index.html
@@ -0,0 +1,140 @@
+<!doctype html>
+<html lang="en" data-composition-variables='[{"id":"data","type":"string","label":"Beat data (JSON)","default":"{}"}]'>
+<head>
+<meta charset="UTF-8" />
+<meta name="viewport" content="width=__W__, height=__H__" />
+<script src="assets/gsap.min.js"></script>
+<style>
+  html, body { margin: 0; width: __W__px; height: __H__px; overflow: hidden; background: transparent; }
+  #root { position: relative; width: 100%; height: 100%; }
+  #panel { position: absolute; top: 300px; left: 72px; right: 72px; color: #fff;
+           font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; }
+  #bar { width: 96px; height: 8px; background: #00b0f0; }
+  h1 { margin: 24px 0 34px; font-size: 76px; line-height: 1.06;
+       text-shadow: 0 3px 14px rgba(0,0,0,.75); }
+  #carts { display: grid; gap: 28px; }
+  .cart { box-sizing: border-box; min-height: 312px; padding: 12px 28px 24px;
+          text-align: center; opacity: 0; background: rgba(11,15,20,.94);
+          border-radius: 24px; border-left: 8px solid #00b0f0;
+          box-shadow: 0 6px 20px rgba(0,0,0,.35); }
+  .cart svg { display: block; width: 510px; height: 214px; margin: 0 auto 8px; }
+  .equation { font-size: 48px; font-weight: 700; line-height: 1.15; }
+  .total { display: inline-block; font-weight: 800; transform-origin: left center; }
+  #takeaway { margin-top: 28px; padding: 18px 26px; border-radius: 16px; opacity: 0;
+              background: rgba(11,15,20,.94); color: #ffcf66; font-size: 48px; font-weight: 800; }
+  #takeaway:empty, #note:empty { display: none; }
+  #note { margin: 16px 0 0; font-size: 28px; text-shadow: 0 2px 8px #000; }
+</style>
+</head>
+<body>
+<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-width="__W__" data-height="__H__">
+  <div id="layer" class="clip" data-start="0" data-duration="__DURATION__" data-track-index="0">
+    <main id="panel">
+      <div id="bar"></div>
+      <h1 id="title"></h1>
+      <div id="carts"></div>
+      <div id="takeaway"></div>
+      <p id="note"></p>
+    </main>
+  </div>
+</div>
+<script>
+  const data = JSON.parse(window.__hyperframes.getVariables().data || "{}");
+  const D = __DURATION__;
+  const duration = Math.min(D, Number(data.duration) > 0 ? Number(data.duration) : D);
+  const tl = gsap.timeline({ paused: true });
+  const ns = "http://www.w3.org/2000/svg";
+  const svgEl = (tag, attrs) => {
+    const el = document.createElementNS(ns, tag);
+    for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
+    return el;
+  };
+  const dollars = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
+  const money = (cents) => dollars.format(cents / 100).replace(/\.00$/, "");
+  const gifts = (count) => `${count} ${count === 1 ? "gift" : "gifts"}`;
+  const title = document.getElementById("title");
+  const note = document.getElementById("note");
+  const takeaway = document.getElementById("takeaway");
+  title.textContent = data.title || "";
+  note.textContent = data.note || "";
+
+  function drawCart(count) {
+    const svg = svgEl("svg", { viewBox: "0 0 510 214", "aria-hidden": "true" });
+    const countLabel = count > 5;
+    const visible = countLabel ? 1 : count;
+    for (let i = 0; i < visible; i += 1) {
+      const x = countLabel ? 182 : 254 - (visible - 1) * 31 + i * 62;
+      const gift = svgEl("g", { transform: `translate(${x} 90)` });
+      gift.append(
+        svgEl("rect", { x: -22, y: 0, width: 44, height: 36, rx: 4, fill: "#0078ab" }),
+        svgEl("rect", { x: -25, y: -5, width: 50, height: 13, rx: 3, fill: "#00b0f0" }),
+        svgEl("path", { d: "M0 36 V-5 M0 -5 C-29 -5 -12 -32 0 -5 C12 -32 29 -5 0 -5",
+                        fill: "none", stroke: "#fff", "stroke-width": 4, "stroke-linejoin": "round" })
+      );
+      svg.append(gift);
+    }
+    if (countLabel) {
+      const label = svgEl("text", { x: 224, y: 119, fill: "#fff", "font-size": 35, "font-weight": 700 });
+      label.textContent = `× ${count}`;
+      svg.append(label);
+    }
+    svg.append(
+      svgEl("path", { d: "M38 38 H84 L121 143 H400 L441 76 H98 M121 143 L110 168 H403",
+                      fill: "none", stroke: "#fff", "stroke-width": 7,
+                      "stroke-linejoin": "round", "stroke-linecap": "round" }),
+      svgEl("circle", { cx: 151, cy: 190, r: 11, fill: "#fff" }),
+      svgEl("circle", { cx: 374, cy: 190, r: 11, fill: "#fff" })
+    );
+    return svg;
+  }
+
+  const carts = (data.items || []).slice(0, 2).map((item, i) => {
+    const count = Number(item.gift_count);
+    const unit = Math.round(Number(item.unit_price) * 100);
+    const total = count * unit;
+    if (!Number.isSafeInteger(count) || count < 1 || !Number.isSafeInteger(total) || unit <= 0) return null;
+    const supplied = Number(item.at ?? (i * duration / 2));
+    const at = Math.min(duration, Math.max(0, Number.isFinite(supplied) ? supplied : 0));
+    const card = document.createElement("section");
+    card.className = "cart";
+    const equation = document.createElement("div");
+    equation.className = "equation";
+    const amount = document.createElement("strong");
+    amount.className = "total";
+    amount.textContent = money(total);
+    equation.append(`${gifts(count)} × ${money(unit)} = `, amount);
+    card.append(drawCart(count), equation);
+    document.getElementById("carts").append(card);
+    tl.fromTo(card, { opacity: 0, y: 24 }, {
+      opacity: 1, y: 0, duration: Math.min(0.22, duration - at), ease: "power2.out"
+    }, at);
+    return { count, total, at, amount };
+  });
+
+  const [top, bottom] = carts;
+  if (top && bottom) {
+    const fewer = top.count - bottom.count;
+    const more = bottom.total - top.total;
+    const comparison = fewer > 0 && more > 0;
+    // When there is a takeaway, emphasize the total that proves it.
+    const focus = comparison ? bottom : carts[data.highlight];
+    const start = Math.max(top.at, bottom.at);
+    const time = (offset) => Math.min(duration, start + offset);
+    if (focus) {
+      tl.to(focus.amount, { color: "#ffcf66", scale: 1.12,
+        duration: time(0.29) - time(0.12), ease: "power2.out" }, time(0.12));
+      tl.to(focus.amount, { scale: 1, duration: time(0.43) - time(0.29),
+        ease: "power2.out" }, time(0.29));
+    }
+    if (comparison) {
+      takeaway.textContent = `${fewer} fewer ${fewer === 1 ? "gift" : "gifts"}, ${money(more)} more.`;
+      tl.fromTo(takeaway, { opacity: 0, y: 14 }, { opacity: 1, y: 0,
+        duration: time(0.39) - time(0.17), ease: "power2.out" }, time(0.17));
+    }
+  }
+  tl.set({}, {}, D);
+  window.__timelines = window.__timelines || {};
+  window.__timelines["main"] = tl;
+</script>
+</body>
+</html>
--- /dev/null
+++ b/shorts/graphics/web/templates/shopping_cart_comparison/template.json
@@ -0,0 +1,17 @@
+{
+  "purpose": "Reveal two shopping carts on narration cues, count the gifts in each, and show how the cart with fewer gifts can cost more.",
+  "use_when": "The narration compares gift quantities and dollar prices. Put the cart with more gifts first. For each cart supply gift_count (a positive whole number), unit_price (dollars per gift), cue (the spoken phrase), label (gift count as text), and value (the total in dollars for the compare fallback).",
+  "item_fields": ["gift_count", "unit_price", "cue", "label", "value"],
+  "min_items": 2,
+  "max_items": 2,
+  "numeric": true,
+  "fallback": "compare",
+  "example": {
+    "title": "Fewer gifts can cost more.",
+    "highlight": 1,
+    "items": [
+      {"gift_count": 2, "unit_price": 20, "cue": "two twenty dollar gifts", "label": "2 gifts", "value": 40, "display": "$40"},
+      {"gift_count": 1, "unit_price": 50, "cue": "One fifty dollar gift", "label": "1 gift", "value": 50, "display": "$50"}
+    ]
+  }
+}
--- /dev/null
+++ b/tests/test_evolved_shopping_cart_comparison.py
@@ -0,0 +1,17 @@
+import unittest
+from unittest.mock import patch
+
+from shorts.graphics import generated
+
+
+class ShoppingCartComparisonTest(unittest.TestCase):
+    def test_registers_and_validates_example_without_web_lane(self):
+        with patch('shorts.graphics.web_render.available', return_value=False):
+            generated.reload()
+            self.assertIn('shopping_cart_comparison', generated.TEMPLATES)
+            template = generated.TEMPLATES['shopping_cart_comparison']
+            self.assertEqual(template.problems(template.example), [])
+            self.assertEqual(template.problems(
+                template.example,
+                vo='Two twenty dollar gifts cost forty dollars. One fifty dollar gift costs more.',
+            ), [])
```
