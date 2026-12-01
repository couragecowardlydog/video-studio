# patch-20261130-131551-17c0: validated

**Proposal:** `evolution/decisions/approval_steps.md`  
**Summary:** Adds the portrait `approval_steps` template for Article 368 amendments that require state ratification. It reveals three unchecked rows in narration order, defaults to cues at 0, 3, and 5 seconds, and keeps the title and source visible through the final hold. Includes an offline registration and validation test. Beat 10 was not rendered here.  
**Root cause:** The registry has no pending-approval checklist, and the generic web template timing replaces explicit item timestamps. The new template supplies its own cue preparation without changing timing for existing templates.  
**Risk:** low  
**Cost:** $0.1072

- attempt 3: validated

## Diff

```diff
--- /dev/null
+++ b/shorts/graphics/web/templates/approval_steps/index.html
@@ -0,0 +1,88 @@
+<!doctype html>
+<!-- Flat checklist adaptation of the ui-3d-reveal registry block (Apache-2.0). -->
+<html lang="en" data-composition-variables='[{"id":"data","type":"string","label":"Beat data (JSON)","default":"{}"}]'>
+<head>
+<meta charset="UTF-8" />
+<meta name="viewport" content="width=__W__, height=__H__" />
+<script src="assets/gsap.min.js"></script>
+<style>
+  * { box-sizing: border-box; }
+  html, body { margin: 0; width: __W__px; height: __H__px; overflow: hidden; background: transparent; }
+  body { color: #fff; font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; }
+  #root { position: relative; width: 100%; height: 100%; }
+  #stage { position: absolute; inset: 390px 128px auto 84px; }
+  #title { margin: 0 0 32px; font-size: 62px; line-height: 1.1; text-shadow: 0 3px 14px #000; }
+  #rows { display: grid; gap: 18px; list-style: none; margin: 0; padding: 0; }
+  .row { display: grid; grid-template-columns: 42px minmax(0, 1fr); gap: 24px;
+         padding: 24px 28px; border: 2px solid #546476; border-radius: 20px;
+         background: rgba(12, 20, 31, .94); opacity: 0; visibility: hidden; }
+  .row.highlight { border-color: #70d8ff; }
+  .box { width: 42px; height: 42px; margin-top: 4px; border: 4px solid #e2edf7; border-radius: 8px; }
+  .label { margin: 0; font-size: 44px; font-weight: 700; line-height: 1.13; overflow-wrap: anywhere; }
+  .detail { margin: 10px 0 0; color: #d9e4ee; font-size: 34px; line-height: 1.22; overflow-wrap: anywhere; }
+  #note { margin: 24px 0 0; color: #fff; font-size: 30px; line-height: 1.25; text-shadow: 0 2px 10px #000, 0 2px 4px #000; }
+</style>
+</head>
+<body>
+<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-width="__W__" data-height="__H__">
+  <div id="layer" class="clip" data-start="0" data-duration="__DURATION__" data-track-index="0">
+    <div id="stage">
+      <h1 id="title"></h1>
+      <ol id="rows"></ol>
+      <p id="note"></p>
+    </div>
+  </div>
+</div>
+<script>
+  const D = __DURATION__;
+  const data = JSON.parse(window.__hyperframes.getVariables().data || "{}");
+  const tl = gsap.timeline({ paused: true });
+  document.getElementById("title").textContent = data.title || "";
+  document.getElementById("note").textContent = data.note || "";
+
+  const rows = document.getElementById("rows");
+  const items = data.items || [];
+  const duration = Number.isFinite(data.duration) && data.duration > 0 ? Math.min(D, data.duration) : D;
+  const enter = Math.min(0.32, duration / 3);
+  const hold = Math.min(0.55, duration / 4);
+  const latest = Math.max(0, duration - enter - hold);
+  let previous = 0;
+  const cues = items.map((item, i) => {
+    const at = Number.isFinite(item.at) ? item.at : [0, 3, 5][i];
+    previous = Math.max(previous, at);
+    return previous;
+  });
+  const last = cues[cues.length - 1] || 0;
+  // Short beats still show every row and leave a final hold.
+  const scale = last > latest ? latest / last : 1;
+
+  items.forEach((item, i) => {
+    const row = document.createElement("li");
+    row.className = "row" + (i === data.highlight ? " highlight" : "");
+    const box = document.createElement("span");
+    box.className = "box";
+    box.setAttribute("role", "checkbox");
+    box.setAttribute("aria-checked", "false");
+    box.setAttribute("aria-label", item.label);
+    const copy = document.createElement("div");
+    const label = document.createElement("p");
+    label.className = "label";
+    label.textContent = item.label;
+    copy.appendChild(label);
+    if (item.detail) {
+      const detail = document.createElement("p");
+      detail.className = "detail";
+      detail.textContent = item.detail;
+      copy.appendChild(detail);
+    }
+    row.append(box, copy);
+    rows.appendChild(row);
+    tl.fromTo(row, { autoAlpha: 0, y: 16 },
+      { autoAlpha: 1, y: 0, duration: enter, ease: "power2.out", immediateRender: false }, cues[i] * scale);
+  });
+  tl.set({}, {}, D);
+  window.__timelines = window.__timelines || {};
+  window.__timelines["main"] = tl;
+</script>
+</body>
+</html>
--- /dev/null
+++ b/shorts/graphics/web/templates/approval_steps/prepare.py
@@ -0,0 +1,15 @@
+"""Preserve explicit cue seconds when no narration phrase matches."""
+import math
+
+
+SAMPLE_CUES = (0, 3, 5)
+
+
+def prepare(tpl):
+    items = []
+    for item, default in zip(tpl.items, SAMPLE_CUES):
+        at = item.get("at", default)
+        if not isinstance(at, (int, float)) or not math.isfinite(at):
+            at = default
+        items.append({**item, "at": tpl.cue(item, at)})
+    return {"data": {"items": items}, "assets": {}}
--- /dev/null
+++ b/shorts/graphics/web/templates/approval_steps/template.json
@@ -0,0 +1,32 @@
+{
+  "purpose": "a three-row checklist of pending approvals, revealed in spoken order with every box staying unchecked; use detail for the voting threshold, note for the source, and at for fallback cue seconds",
+  "use_when": "the narration covers the remaining approvals for a Constitution of India Article 368 amendment that requires state ratification; do not use this three-step graphic for other amendments. Put the rows in spoken order and use when for the step labels in the timeline fallback",
+  "item_fields": ["when", "label"],
+  "min_items": 3,
+  "max_items": 3,
+  "numeric": false,
+  "fallback": "timeline",
+  "example": {
+    "title": "Remaining approvals",
+    "note": "Source: Constitution of India, Article 368",
+    "highlight": -1,
+    "items": [
+      {
+        "when": "Step 1",
+        "label": "Both Houses of Parliament",
+        "detail": "In each House: a majority of the total membership and at least two-thirds of members present and voting",
+        "at": 0
+      },
+      {
+        "when": "Step 2",
+        "label": "Ratification by at least half of state legislatures",
+        "at": 3
+      },
+      {
+        "when": "Step 3",
+        "label": "President’s assent",
+        "at": 5
+      }
+    ]
+  }
+}
--- /dev/null
+++ b/tests/test_evolved_approval_steps.py
@@ -0,0 +1,14 @@
+import unittest
+from unittest.mock import patch
+
+from shorts.graphics import generated
+from shorts.graphics.generated import web
+
+
+class ApprovalStepsTest(unittest.TestCase):
+    def test_registered_example_validates_without_web_lane(self):
+        generated.reload()
+        self.assertIn("approval_steps", generated.TEMPLATES)
+        template = generated.TEMPLATES["approval_steps"]
+        with patch.object(web.web_render, "available", return_value=False):
+            self.assertEqual(template.problems(template.example), [])
```

Apply with `python -m shorts.studio patch apply patch-20261130-131551-17c0` (re-runs the suite and rolls back on failure).
