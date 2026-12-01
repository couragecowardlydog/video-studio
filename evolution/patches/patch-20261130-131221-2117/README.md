# patch-20261130-131221-2117: failed

**Proposal:** `evolution/decisions/expanding_seat_grid.md`  
**Summary:** Add the portrait seat-grid template and an offline registration test. Use `highlight: -1` for the opening and beat 5 replay, `0` for beat 4’s static 100-seat grid, and `1` for a static 150-seat grid. The previous attempt passed the focused test, but the full suite errored because the existing scout test received an empty registry. The available excerpt does not show that test’s setup, so this patch leaves its checks intact. Lint and rendering have not been run.  
**Root cause:** The compare template can display the totals but cannot show one cell per seat or add rows without shifting the existing grid. The prior full-suite error is separate from template discovery: the scout test expected a `flight-path` registry entry and received no entries. The supplied output does not establish why.  
**Risk:** medium  
**Cost:** $0.2048

- attempt 2: the full test suite fails with the fix
- attempt 4: the full test suite fails with the fix

## Diff

```diff
--- /dev/null
+++ b/shorts/graphics/web/templates/expanding_seat_grid/index.html
@@ -0,0 +1,84 @@
+<!doctype html>
+<!-- Tile layout and staggered opacity reveal adapted from the Apache-2.0 HyperFrames transitions-grid registry block. -->
+<html lang="en" data-composition-variables='[{"id":"data","type":"string","label":"Beat data (JSON)","default":"{}"}]'>
+<head>
+<meta charset="UTF-8" />
+<meta name="viewport" content="width=__W__, height=__H__" />
+<script src="assets/gsap.min.js"></script>
+<style>
+  html, body { margin: 0; width: __W__px; height: __H__px; overflow: hidden; background: transparent; }
+  #root { position: relative; width: 100%; height: 100%; color: #fff; font-family: Arial, sans-serif; }
+  #title, #stats, #note { position: absolute; left: 112px; box-sizing: border-box; border-radius: 16px; background: #131d2d; }
+  #title { top: 236px; width: 824px; margin: 0; padding: 14px 20px; font-size: 59px; line-height: 1.06; }
+  #stats { top: 402px; display: grid; grid-template-columns: 420px auto; padding: 9px 20px;
+           font-size: 39px; font-weight: 700; font-variant-numeric: tabular-nums; }
+  #share { color: #fbc75c; }
+  #grid-container { position: absolute; top: 490px; left: 112px; display: grid;
+                    grid-template-rows: repeat(15, 62px); row-gap: 10px; }
+  .seat-row { display: grid; grid-template-columns: repeat(10, 62px); column-gap: 10px; }
+  .seat { border: 2px solid #e4edf7; border-radius: 9px; background: #74859d; }
+  .seat.hot { border-color: #fff0b5; background: #fbc75c; }
+  #note { top: 1584px; margin: 0; padding: 12px 20px; white-space: pre-line;
+          color: #edf2f9; font-size: 29px; line-height: 1.3; }
+  #title:empty, #note:empty { display: none; }
+</style>
+</head>
+<body>
+<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-width="__W__" data-height="__H__">
+  <div id="layer" class="clip" data-start="0" data-duration="__DURATION__" data-track-index="0">
+    <h1 id="title"></h1>
+    <div id="stats" hidden><span id="count"></span><span id="share"></span></div>
+    <div id="grid-container" aria-hidden="true"></div>
+    <p id="note"></p>
+  </div>
+</div>
+<script>
+  const D = __DURATION__;
+  const data = JSON.parse(window.__hyperframes.getVariables().data || "{}");
+  const tl = gsap.timeline({ paused: true });
+  const [start, end] = data.items || [];
+  const columns = 10, highlighted = 2, maxRows = 15;
+  const rowsFor = (item) => item && Number.isInteger(item.value) && item.value % columns === 0
+    ? Math.max(0, Math.min(maxRows, item.value / columns)) : 0;
+  const startRows = rowsFor(start), endRows = rowsFor(end);
+  const byId = (id) => document.getElementById(id);
+  byId("title").textContent = data.title || "";
+  byId("note").textContent = data.note || "";
+
+  if (startRows && endRows >= startRows) {
+    const staticEnd = data.highlight === 1;
+    const initialRows = staticEnd ? endRows : startRows;
+    const shownRows = data.highlight === 0 ? startRows : endRows;
+    const scale = Math.min(1, (Number(data.duration) || D) / 2.25);
+    const revealAt = Number.isFinite(end.at) ? end.at : scale;
+    const step = scale / Math.max(1, endRows - startRows);
+    const grid = byId("grid-container"), count = byId("count");
+    const caption = (rows) => `${rows * highlighted} of ${rows * columns} seats`;
+    byId("stats").hidden = false;
+    count.textContent = caption(initialRows);
+    byId("share").textContent = `· ${100 * highlighted / columns}%`;
+
+    for (let r = 0; r < shownRows; r++) {
+      const row = document.createElement("div");
+      row.className = "seat-row";
+      for (let c = 0; c < columns; c++) {
+        const seat = document.createElement("div");
+        seat.className = c < highlighted ? "seat hot" : "seat";
+        row.appendChild(seat);
+      }
+      grid.appendChild(row);
+      if (r >= initialRows) {
+        row.style.opacity = "0";
+        const at = revealAt + (r - startRows) * step;
+        tl.to(row, { opacity: 1, duration: step, ease: "power2.out" }, at);
+        tl.set(count, { textContent: caption(r + 1) }, at + step);
+      }
+    }
+  }
+
+  tl.set({}, {}, D);
+  window.__timelines = window.__timelines || {};
+  window.__timelines["main"] = tl;
+</script>
+</body>
+</html>
--- /dev/null
+++ b/shorts/graphics/web/templates/expanding_seat_grid/prepare.py
@@ -0,0 +1,7 @@
+def prepare(tpl):
+    # This comparison opens immediately and reveals on a fixed editorial beat,
+    # not on the default item cues. Only compress timings for very short clips.
+    scale = min(1.0, tpl.duration / 2.25)
+    items = [{**item, "at": k * scale} for k, item in enumerate(tpl.items)]
+    settled = 0 if tpl.spec.get("highlight") in (0, 1) else 2 * scale
+    return {"data": {"items": items}, "assets": {}, "settled": settled or None}
--- /dev/null
+++ b/shorts/graphics/web/templates/expanding_seat_grid/template.json
@@ -0,0 +1,18 @@
+{
+  "purpose": "Show why the highlighted seat count can grow while its share stays at 20%, using one tile per seat and highlighting the left two columns.",
+  "use_when": "For the illustrative 100-to-150-seat comparison. Supply both totals in order and keep the two-line note from the example. Use highlight -1 to play the expansion (opening and beat 5), 0 to hold the first grid (beat 4), or 1 to hold the final grid. Allow four seconds for the complete sequence.",
+  "item_fields": ["label", "value", "display"],
+  "min_items": 2,
+  "max_items": 2,
+  "numeric": true,
+  "fallback": "compare",
+  "example": {
+    "title": "More highlighted seats. Same share.",
+    "note": "Illustration—not actual Lok Sabha seats\nSource: fact desk calculation.",
+    "highlight": -1,
+    "items": [
+      {"label": "Starting grid", "value": 100, "display": "20 of 100 seats · 20%"},
+      {"label": "Expanded grid", "value": 150, "display": "30 of 150 seats · 20%"}
+    ]
+  }
+}
--- /dev/null
+++ b/tests/test_evolved_expanding_seat_grid.py
@@ -0,0 +1,11 @@
+import unittest
+
+from shorts.graphics import generated
+
+
+class ExpandingSeatGridTest(unittest.TestCase):
+    def test_discovery_and_example_validation(self):
+        generated.reload()
+        self.assertIn("expanding_seat_grid", generated.TEMPLATES)
+        template = generated.TEMPLATES["expanding_seat_grid"]
+        self.assertEqual(template.problems(template.example), [])
```
