# patch-20261130-131440-805d: failed

**Proposal:** `evolution/decisions/hypothetical_constituency_boundary.md`  
**Summary:** I need to inspect the failing studio test and the web renderer before revising the patch.  
**Root cause:** The full suite fails because the capability scout returns an empty component registry where the test expects `flight-path`. The supplied output does not establish why that registry is empty or whether the new template affects it.  
**Risk:** low  
**Cost:** $0.1191

- attempt 3: the full test suite fails with the fix

## Diff

```diff
--- /dev/null
+++ b/shorts/graphics/web/templates/hypothetical_constituency_boundary/index.html
@@ -0,0 +1,93 @@
+<!doctype html>
+<html lang="en" data-composition-variables='[{"id":"data","type":"string","label":"Beat data (JSON)","default":"{}"}]'>
+<head>
+<meta charset="UTF-8" />
+<meta name="viewport" content="width=__W__, height=__H__" />
+<script src="assets/gsap.min.js"></script>
+<style>
+  html, body { margin: 0; width: __W__px; height: __H__px; overflow: hidden; background: transparent; }
+  #root { position: relative; width: 100%; height: 100%; }
+  #layer, svg { position: absolute; inset: 0; }
+  #bar { position: absolute; left: 72px; top: 300px; width: 96px; height: 8px; background: #00b0f0; }
+  #title { position: absolute; left: 72px; right: 72px; top: 332px; color: #fff;
+           font: 700 46px "Helvetica Neue", Helvetica, Arial, sans-serif;
+           text-shadow: 0 2px 10px #101925, 0 2px 4px #101925; }
+  #readout { position: absolute; left: 150px; right: 150px; top: 1256px; padding: 18px 24px;
+             border-radius: 16px; border-left: 10px solid; background: #152437; color: #fff;
+             text-align: center; font: 700 54px "Helvetica Neue", Helvetica, Arial, sans-serif; }
+</style>
+</head>
+<body>
+<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-width="__W__" data-height="__H__">
+  <div id="layer" class="clip" data-start="0" data-duration="__DURATION__" data-track-index="0" hidden>
+    <div id="bar"></div>
+    <div id="title"></div>
+    <svg width="__W__" height="__H__" viewBox="0 0 1080 1920" aria-hidden="true">
+      <defs>
+        <clipPath id="map-panel"><rect x="72" y="420" width="936" height="800" rx="28" /></clipPath>
+      </defs>
+      <g clip-path="url(#map-panel)">
+        <polygon id="region-a" fill="#c8e9f8" />
+        <polygon id="region-b" fill="#ffe7bb" />
+        <polyline id="boundary" fill="none" stroke="#152437" stroke-width="9" stroke-linejoin="round" />
+      </g>
+      <rect x="72" y="420" width="936" height="800" rx="28" fill="none" stroke="#152437" stroke-width="4" />
+      <g id="home">
+        <path d="M0 0 C-9 -15 -41 -41 -41 -66 A41 41 0 0 1 41 -66 C41 -41 9 -15 0 0Z"
+              fill="#152437" stroke="#fff" stroke-width="5" stroke-linejoin="round" />
+        <path d="M-23 -69 L0 -89 L23 -69 H17 V-49 H5 V-63 H-5 V-49 H-17 V-69 Z" fill="#fff" />
+      </g>
+    </svg>
+    <div id="readout"></div>
+  </div>
+</div>
+<script>
+  const D = __DURATION__;
+  const data = JSON.parse(window.__hyperframes.getVariables().data || "{}");
+  const tl = gsap.timeline({ paused: true });
+  const [before, after] = data.items || [];
+  const start = before?.boundary, end = after?.boundary, pin = before?.pin;
+  const byId = (id) => document.getElementById(id);
+  if (Array.isArray(start) && Array.isArray(end) && start.length >= 2 && start.length === end.length &&
+      start.every(Number.isFinite) && end.every(Number.isFinite) &&
+      Array.isArray(pin) && pin.length === 2 && pin.every(Number.isFinite)) {
+    const left = 72, right = 1008, top = 420, bottom = 1220;
+    const [px, py] = pin;
+    const step = (bottom - top) / (start.length - 1);
+    const row = Math.max(0, Math.min(start.length - 1, (py - top) / step));
+    const i = Math.min(start.length - 2, Math.floor(row));
+    const mix = (a, b, t) => a + (b - a) * t;
+    const line = byId("boundary"), regionA = byId("region-a"), regionB = byId("region-b");
+    const readout = byId("readout");
+    byId("title").textContent = data.title || "";
+    byId("home").setAttribute("transform", `translate(${px} ${py})`);
+
+    function draw(progress) {
+      const xs = start.map((x, k) => mix(x, end[k], progress));
+      const points = xs.map((x, k) => `${x},${top + k * step}`).join(" ");
+      line.setAttribute("points", points);
+      regionA.setAttribute("points", `${left},${top} ${points} ${left},${bottom}`);
+      regionB.setAttribute("points", `${right},${top} ${points} ${right},${bottom}`);
+      // Sample the very same segment that is drawn at the pin tip's height.
+      const onB = px >= mix(xs[i], xs[i + 1], row - i);
+      readout.textContent = onB ? after.label : before.label;
+      readout.style.borderLeftColor = onB ? "#ffe7bb" : "#c8e9f8";
+    }
+
+    let progress = 0;
+    // A tweened setter keeps geometry and text in sync even on callback-suppressed seeks.
+    const state = {
+      get progress() { return progress; },
+      set progress(value) { progress = value; draw(value); },
+    };
+    draw(0);
+    byId("layer").hidden = false;
+    const scale = Math.min(1, (data.duration || D) / 5);
+    tl.to(state, { progress: 1, duration: 2 * scale, ease: "power1.inOut" }, 1.5 * scale);
+  }
+  tl.set({}, {}, D);
+  window.__timelines = window.__timelines || {};
+  window.__timelines["main"] = tl;
+</script>
+</body>
+</html>
--- /dev/null
+++ b/shorts/graphics/web/templates/hypothetical_constituency_boundary/template.json
@@ -0,0 +1,16 @@
+{
+  "purpose": "Show a fixed home changing from Constituency A to Constituency B as a fictional boundary moves past it.",
+  "use_when": "Explaining a boundary change without real places or assignments. Use the example title and labels. Each boundary is an array of x coordinates at evenly spaced rows from y=420 to y=1220; use the same number of points in both arrays, all between x=72 and x=1008. At the pin's y, the first boundary must be to its right and the second to its left. Include pin [x, y] only on the first item, within x=150–930 and y=570–1070.",
+  "item_fields": ["when", "label", "boundary"],
+  "min_items": 2,
+  "max_items": 2,
+  "numeric": false,
+  "fallback": "timeline",
+  "example": {
+    "title": "Hypothetical constituency map",
+    "items": [
+      {"when": "Before", "label": "Constituency A", "pin": [540, 855], "boundary": [658, 744, 688, 758, 682]},
+      {"when": "After", "label": "Constituency B", "boundary": [282, 382, 340, 436, 362]}
+    ]
+  }
+}
--- /dev/null
+++ b/tests/test_evolved_hypothetical_constituency_boundary.py
@@ -0,0 +1,12 @@
+import unittest
+
+from shorts.graphics import generated
+
+
+class HypotheticalConstituencyBoundaryTest(unittest.TestCase):
+    def test_registered_example_is_valid(self):
+        generated.reload()
+        name = "hypothetical_constituency_boundary"
+        self.assertIn(name, generated.TEMPLATES)
+        template = generated.TEMPLATES[name]
+        self.assertEqual(template.problems(template.example), [])
```
