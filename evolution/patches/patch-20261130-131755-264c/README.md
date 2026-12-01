# patch-20261130-131755-264c: validated

**Proposal:** `evolution/decisions/expanding_seat_grid.md`  
**Summary:** Add an offline HyperFrames seat-grid template that opens at 20 of 100 seats, reveals five new rows without moving the original tiles, and holds at 30 of 150 seats with the same 20% badge and a persistent illustration disclaimer. Add a registry test; HyperFrames lint and rendering remain to be run after applying the patch.  
**Root cause:** The existing compare template can show the two counts, but it cannot show the bloc growing in place while its share stays fixed. The web registry discovers templates by folder, so no registry change is needed.  
**Risk:** low  
**Cost:** $0.0642

- attempt 2: validated

## Diff

```diff
--- /dev/null
+++ b/shorts/graphics/web/templates/expanding_seat_grid/index.html
@@ -0,0 +1,92 @@
+<!doctype html>
+<html lang="en" data-composition-variables='[{"id":"data","type":"string","label":"Beat data (JSON)","default":"{}"}]'>
+<head>
+<meta charset="UTF-8" />
+<meta name="viewport" content="width=__W__, height=__H__" />
+<script src="assets/gsap.min.js"></script>
+<style>
+  html, body { margin: 0; width: __W__px; height: __H__px; overflow: hidden; background: transparent; }
+  #root { position: relative; width: 100%; height: 100%; color: #f5f8fc; font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; }
+  #board { position: absolute; top: 296px; left: 60px; right: 60px; box-sizing: border-box;
+           padding: 38px; border-radius: 32px; background: #111d2d; }
+  #note { margin: 0; color: #d3ddea; font-size: 32px; font-weight: 600; line-height: 1.2; }
+  #title { margin: 18px 0 24px; font-size: 56px; line-height: 1.05; }
+  #stats { display: flex; align-items: center; justify-content: space-between; gap: 20px; margin-bottom: 28px; }
+  #counts { display: grid; font-size: 48px; font-weight: 750; font-variant-numeric: tabular-nums; }
+  #counts > span { grid-area: 1 / 1; }
+  #share { flex: none; padding: 12px 22px; border-radius: 999px; background: #64efd0; color: #10271f;
+           font-size: 34px; font-weight: 800; }
+  #grid { display: grid; grid-template-rows: repeat(15, 44px); gap: 12px; }
+  .row { display: grid; grid-template-columns: repeat(10, minmax(0, 1fr)); gap: 12px; }
+  .seat { border-radius: 8px; background: #40536d; }
+  .seat.hot { background: #64efd0; }
+  .incoming, #count-after, #takeaway { opacity: 0; }
+  #takeaway { margin: 30px 0 0; min-height: 52px; color: #64efd0; font-size: 44px; font-weight: 750; }
+</style>
+</head>
+<body>
+<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-width="__W__" data-height="__H__">
+  <div id="layer" class="clip" data-start="0" data-duration="__DURATION__" data-track-index="0">
+    <div id="board" hidden>
+      <p id="note"></p>
+      <h1 id="title"></h1>
+      <div id="stats">
+        <div id="counts"><span id="count-before"></span><span id="count-after"></span></div>
+        <div id="share"></div>
+      </div>
+      <div id="grid" aria-hidden="true"></div>
+      <p id="takeaway"></p>
+    </div>
+  </div>
+</div>
+<script>
+  const D = __DURATION__;
+  const d = JSON.parse(window.__hyperframes.getVariables().data || "{}");
+  const tl = gsap.timeline({ paused: true });
+  const [before, after] = d.items || [];
+  const el = (id) => document.getElementById(id);
+
+  if (before && after) {
+    const share = (before.value / before.total) * 100;
+    const highlightedColumns = before.value / (before.total / 10);
+    const count = (item) => `${item.value} of ${item.total} seats`;
+    el("title").textContent = d.title || "";
+    el("note").textContent = d.note || "";
+    el("count-before").textContent = count(before);
+    el("count-after").textContent = count(after);
+    el("share").textContent = `${share}% share`;
+    el("takeaway").textContent = `${after.value - before.value} more seats. Same ${share}% share.`;
+
+    const incoming = [];
+    for (let r = 0; r < after.total / 10; r++) {
+      const row = document.createElement("div");
+      row.className = "row";
+      if (r >= before.total / 10) {
+        row.classList.add("incoming");
+        incoming.push(row);
+      }
+      for (let c = 0; c < 10; c++) {
+        const seat = document.createElement("span");
+        seat.className = c < highlightedColumns ? "seat hot" : "seat";
+        row.appendChild(seat);
+      }
+      el("grid").appendChild(row);
+    }
+    el("board").hidden = false;
+
+    if (incoming.length) {
+      const revealStart = after.at;
+      const revealSpan = 1.5 * Math.min(1, (d.duration || D) / 4);
+      const perRow = revealSpan / incoming.length;
+      tl.to(incoming, { opacity: 1, duration: perRow, stagger: perRow, ease: "power1.out" }, revealStart);
+      tl.set("#count-before", { opacity: 0 }, revealStart + revealSpan);
+      tl.set("#count-after, #takeaway", { opacity: 1 }, revealStart + revealSpan);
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
@@ -0,0 +1,20 @@
+def prepare(tpl):
+    before, after = tpl.items
+    totals = [item.get("total") for item in (before, after)]
+    if any(total not in range(10, 151, 10) for total in totals) or totals[0] >= totals[1]:
+        raise ValueError("seat grid needs increasing multiples of ten, up to 150 seats")
+
+    columns = [item["value"] / (total / 10) for item, total in zip((before, after), totals)]
+    if columns[0] not in range(1, 11) or columns[0] != columns[1]:
+        raise ValueError("seat grid needs the same whole number of highlighted columns in both states")
+
+    # Preserve the four-second choreography, scaling it down only for shorter beats.
+    scale = min(1.0, tpl.duration / 4)
+    return {
+        "data": {
+            "note": tpl.spec.get("note") or "Illustration — not actual Lok Sabha seats",
+            "items": [{**before, "at": 0}, {**after, "at": scale}],
+        },
+        "assets": {},
+        "settled": 2.5 * scale,
+    }
--- /dev/null
+++ b/shorts/graphics/web/templates/expanding_seat_grid/template.json
@@ -0,0 +1,17 @@
+{
+  "purpose": "Reveal new rows of an illustrative seat grid while a highlighted bloc grows and its percentage share stays fixed.",
+  "use_when": "Use two illustrative snapshots in increasing order. Put the highlighted seat count in value and the full seat count in total. Both totals must be multiples of ten, at most 150, and the same whole number of columns must be highlighted in both snapshots. Include a note identifying the figures as illustrative.",
+  "item_fields": ["label", "value", "total"],
+  "min_items": 2,
+  "max_items": 2,
+  "numeric": true,
+  "fallback": "compare",
+  "example": {
+    "title": "More seats, same share",
+    "note": "Illustration — not actual Lok Sabha seats",
+    "items": [
+      {"label": "Before", "value": 20, "total": 100, "display": "20 of 100 seats"},
+      {"label": "After", "value": 30, "total": 150, "display": "30 of 150 seats"}
+    ]
+  }
+}
--- /dev/null
+++ b/tests/test_evolved_expanding_seat_grid.py
@@ -0,0 +1,14 @@
+import unittest
+from unittest.mock import patch
+
+from shorts.graphics import generated
+from shorts.graphics.generated import web
+
+
+class ExpandingSeatGridTest(unittest.TestCase):
+    def test_registered_example_validates_without_web_lane(self):
+        generated.reload()
+        self.assertIn("expanding_seat_grid", generated.TEMPLATES)
+        template = generated.TEMPLATES["expanding_seat_grid"]
+        with patch.object(web.web_render, "available", return_value=False):
+            self.assertEqual(template.problems(template.example), [])
```

Apply with `python -m shorts.studio patch apply patch-20261130-131755-264c` (re-runs the suite and rolls back on failure).
