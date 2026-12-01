# patch-20261130-121220-c075: failed

**Proposal:** `evolution/decisions/orders_versus_spending.md`  
**Summary:** The new template’s discovery test passed with the patch, but the full suite failed in the scout’s reuse test. I need to inspect that test’s setup before revising the patch.  
**Root cause:** The scout test expected a registry result named flight-path, but the registry list was empty. The traceback does not show why the list was empty or whether template discovery changed it.  
**Risk:** medium  
**Cost:** $0.1166

- attempt 3: the full test suite fails with the fix

## Diff

```diff
--- /dev/null
+++ b/shorts/graphics/web/templates/orders_versus_spending/index.html
@@ -0,0 +1,112 @@
+<!doctype html>
+<html lang="en" data-composition-variables='[{"id":"data","type":"string","label":"Beat data (JSON)","default":"{}"}]'>
+<head>
+<meta charset="UTF-8" />
+<meta name="viewport" content="width=__W__, height=__H__" />
+<script src="assets/gsap.min.js"></script>
+<style>
+  html, body { margin: 0; width: __W__px; height: __H__px; overflow: hidden; background: transparent; }
+  body { color: #f7faff; font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; }
+  #root { position: relative; width: 100%; height: 100%; }
+  #stack { position: absolute; top: 270px; left: 72px; width: 860px; }
+  #title { margin: 0 0 18px; font-size: 49px; line-height: 1.1; text-shadow: 0 2px 12px #07121e, 0 0 4px #07121e; }
+  .card, #diagram, #note { box-sizing: border-box; border: 2px solid #4a6377; border-radius: 24px; }
+  .card { padding: 19px 34px 24px; background: #102335; }
+  #adobe-card { background: #27213a; border-color: #786691; }
+  .source { font-size: 33px; line-height: 1.15; font-weight: 750; }
+  .value { color: #a8eaff; font-size: 112px; line-height: 1.02; font-weight: 900; letter-spacing: -3px; }
+  #adobe-card .value { color: #e4d0ff; }
+  .metric { font-size: 40px; line-height: 1.13; font-weight: 650; overflow-wrap: anywhere; }
+  #separator { margin: 12px 0; padding: 9px 18px; border-radius: 12px; background: #192635;
+               font-size: 32px; line-height: 1.1; font-weight: 700; text-align: center; }
+  #diagram { margin: 16px 0 0; padding: 20px 24px 15px; background: #132633; text-align: center; }
+  #diagram figcaption { font-size: 38px; font-weight: 750; line-height: 1.15; }
+  #diagram svg { display: block; width: 100%; height: 188px; margin-top: 6px; }
+  #note { margin: 16px 0 0; padding: 22px 28px; background: #17212c;
+          font-size: 37px; line-height: 1.22; font-weight: 600; }
+  .reveal, #branches, .item-icon { opacity: 0; }
+</style>
+</head>
+<body>
+<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-width="__W__" data-height="__H__">
+  <div id="layer" class="clip" data-start="0" data-duration="__DURATION__" data-track-index="0">
+    <div id="stack">
+      <h1 id="title" class="reveal"></h1>
+      <section id="orders-card" class="card reveal">
+        <div class="source"></div><div class="value"></div><div class="metric"></div>
+      </section>
+      <p id="separator" class="reveal"></p>
+      <section id="adobe-card" class="card reveal">
+        <div class="source"></div><div class="value"></div><div class="metric"></div>
+      </section>
+      <figure id="diagram" class="reveal">
+        <figcaption></figcaption>
+        <svg viewBox="0 0 700 188" aria-hidden="true" fill="none" stroke-linecap="round" stroke-linejoin="round">
+          <path id="branches" d="M350 67V96 M150 119V96H550V119 M350 96V119" stroke="#8ca6b8" stroke-width="5" />
+          <g stroke="#f7faff" stroke-width="5">
+            <path d="M320 9H380V65L370 59L360 65L350 59L340 65L330 59L320 65Z" />
+            <path d="M333 25H367M333 39H359" />
+          </g>
+          <g stroke="#a8eaff" stroke-width="5">
+            <path class="item-icon" d="M119 139L139 128L150 137L161 128L181 139L173 153L167 150V176H133V150L127 153Z" />
+            <g class="item-icon"><path d="M328 130H365V173H328Z M365 138H372C385 138 385 158 372 158H365" /></g>
+            <g class="item-icon"><path d="M540 129H560V174H540Z" /><path d="M540 143H560" /></g>
+          </g>
+        </svg>
+      </figure>
+      <p id="note" class="reveal"></p>
+    </div>
+  </div>
+</div>
+<script>
+  const D = __DURATION__;
+  const data = JSON.parse(window.__hyperframes.getVariables().data || "{}");
+  const scale = Math.min(1, D / 9);
+  const tl = gsap.timeline({ paused: true });
+  const fill = (selector, text) => {
+    document.querySelector(selector).textContent = text ?? "";
+  };
+  const reveal = (selector, at, span = 0.42) => {
+    tl.fromTo(selector, { opacity: 0, y: 16 },
+      { opacity: 1, y: 0, duration: span * scale, ease: "power3.out" }, at);
+  };
+
+  if (data.title) {
+    fill("#title", data.title);
+    reveal("#title", 0);
+  } else {
+    document.getElementById("title").hidden = true;
+  }
+
+  const items = data.items || [];
+  ["#orders-card", "#adobe-card"].forEach((selector, i) => {
+    const item = items[i];
+    if (!item) return;
+    const at = item.at ?? (2 * i * scale);
+    for (const [field, cls] of [["source", "source"], ["value", "value"], ["label", "metric"]]) {
+      fill(`${selector} .${cls}`, item[field]);
+    }
+    reveal(selector, at);
+    if (i === 1 && data.separator) {
+      fill("#separator", data.separator);
+      reveal("#separator", at);
+    }
+  });
+
+  if (data.illustrationLabel) {
+    fill("#diagram figcaption", data.illustrationLabel);
+    reveal("#diagram", 4 * scale);
+    tl.to("#branches", { opacity: 1, duration: 0.2 * scale }, 4.28 * scale);
+    tl.to(".item-icon", { opacity: 1, duration: 0.28 * scale, stagger: 0.09 * scale }, 4.48 * scale);
+  }
+  if (data.note) {
+    fill("#note", data.note);
+    reveal("#note", 6 * scale);
+  }
+
+  tl.set({}, {}, D);
+  window.__timelines = window.__timelines || {};
+  window.__timelines["main"] = tl;
+</script>
+</body>
+</html>
--- /dev/null
+++ b/shorts/graphics/web/templates/orders_versus_spending/prepare.py
@@ -0,0 +1,11 @@
+def prepare(tpl):
+    # Preserve the nine-second beat structure, compressing it only for shorter beats.
+    scale = min(1.0, tpl.duration / 9.0)
+    return {
+        "data": {
+            "items": [{**item, "at": 2 * k * scale} for k, item in enumerate(tpl.items)],
+            "separator": "Different datasets · Different measures",
+            "illustrationLabel": "One order can contain several items.",
+        },
+        "assets": {},
+    }
--- /dev/null
+++ b/shorts/graphics/web/templates/orders_versus_spending/template.json
@@ -0,0 +1,17 @@
+{
+  "purpose": "two separately sourced cards for online orders and spending, followed by an unnumbered receipt-to-items illustration and a caveat",
+  "use_when": "the story cites changes in online orders and spending from different datasets. Put the orders item first and spending second. Give each a source, a formatted value, a metric label and a when caption combining source and value for the text fallback. Put the limits of the evidence in note. Do not use for a like-for-like comparison.",
+  "item_fields": ["source", "value", "label", "when"],
+  "min_items": 2,
+  "max_items": 2,
+  "numeric": false,
+  "fallback": "timeline",
+  "example": {
+    "title": "Orders and spending",
+    "note": "Neither figure tells us how many items were bought, whether the same goods cost more, or whether shoppers saved money.",
+    "items": [
+      {"source": "Salesforce", "value": "About 5%", "label": "more U.S. online orders.", "when": "Salesforce · About 5%"},
+      {"source": "Adobe", "value": "11.1%", "label": "higher spending", "when": "Adobe · 11.1%"}
+    ]
+  }
+}
--- /dev/null
+++ b/tests/test_evolved_orders_versus_spending.py
@@ -0,0 +1,12 @@
+import unittest
+
+from shorts.graphics import generated
+
+
+class OrdersVersusSpendingTest(unittest.TestCase):
+    def test_discovered_example_validates(self):
+        generated.reload()
+        name = "orders_versus_spending"
+        self.assertIn(name, generated.TEMPLATES)
+        template = generated.TEMPLATES[name]
+        self.assertEqual(template.problems(template.example), [])
```
