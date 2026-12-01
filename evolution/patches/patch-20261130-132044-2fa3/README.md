# patch-20261130-132044-2fa3: validated

**Proposal:** `evolution/decisions/hypothetical_constituency_boundary.md`  
**Summary:** Add an offline HyperFrames template that shows a constituency boundary moving across a fixed home pin. The six-second example holds the before view for two seconds, moves the boundary for two seconds, and holds the after view for two seconds. Both constituencies are labeled directly, and the hypothetical-map disclaimer stays visible throughout. The patch includes the registry test; lint and rendering have not been run here.  
**Root cause:** The registry has no template for a changing constituency boundary. Existing maps are designed for real geography, and seat grids cannot show a fixed address changing constituencies.  
**Risk:** low  
**Cost:** $0.0961

- attempt 3: validated

## Diff

```diff
--- /dev/null
+++ b/shorts/graphics/web/templates/hypothetical_constituency_boundary/index.html
@@ -0,0 +1,120 @@
+<!doctype html>
+<html lang="en" data-composition-variables='[{"id":"data","type":"string","label":"Beat data (JSON)","default":"{}"}]'>
+<head>
+<meta charset="UTF-8" />
+<meta name="viewport" content="width=__W__, height=__H__" />
+<script src="assets/gsap.min.js"></script>
+<style>
+  html, body { margin: 0; width: __W__px; height: __H__px; overflow: hidden; background: transparent; }
+  #root { position: relative; width: 100%; height: 100%; color: #fff; font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; }
+  #bar { position: absolute; left: 72px; top: 300px; width: 96px; height: 8px; background: #00b0f0; }
+  #kicker { position: absolute; left: 72px; top: 330px; width: 936px; color: #00b0f0; font-size: 32px; font-weight: 700; letter-spacing: 2px; text-transform: uppercase; text-shadow: 0 2px 10px #000; }
+  .label { box-sizing: border-box; background: #101820; border-radius: 14px; font-weight: 700; }
+  #notice { position: absolute; left: 72px; top: 390px; padding: 10px 20px; font-size: 28px; border-left: 6px solid #00b0f0; }
+  #phase { position: absolute; left: 72px; top: 468px; padding: 9px 22px; font-size: 38px; }
+  #panel { position: absolute; left: 72px; top: 550px; width: 936px; height: 760px; border-radius: 24px; overflow: hidden; }
+  .region { position: absolute; top: 62px; width: 234px; padding: 10px 12px; text-align: center; font-size: 34px; line-height: 1.1; overflow-wrap: anywhere; }
+  #label-a { left: 20px; border-left: 6px solid #73d7f2; }
+  #label-b { right: 20px; border-left: 6px solid #ffbd69; }
+  #caption { position: absolute; left: 72px; top: 1346px; width: 936px; padding: 18px 24px; font-size: 48px; line-height: 1.15; overflow-wrap: anywhere; }
+</style>
+</head>
+<body>
+<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-width="__W__" data-height="__H__">
+  <div id="layer" class="clip" data-start="0" data-duration="__DURATION__" data-track-index="0">
+    <div id="bar"></div>
+    <div id="kicker"></div>
+    <div id="notice" class="label"></div>
+    <div id="phase" class="label"></div>
+    <div id="panel">
+      <svg width="936" height="760" viewBox="0 0 936 760" aria-hidden="true">
+        <rect width="936" height="760" fill="#6c4827" />
+        <polygon id="region-a" fill="#24546d" />
+        <g fill="none" stroke="#f2efdb" stroke-linecap="round" stroke-linejoin="round">
+          <path opacity=".38" stroke-width="10" d="M-24 225 L165 249 350 204 620 273 960 213 M-24 518 L208 461 373 481 597 523 960 482 M134 -20 L165 249 208 461 160 780 M774 -20 L750 260 799 502 735 780" />
+          <path opacity=".26" stroke-width="5" d="M-12 96 L152 118 302 87 479 102 645 125 766 108 949 124 M-12 363 L186 354 359 325 581 369 771 388 949 336 M-12 664 L183 641 378 642 559 672 773 632 949 651 M291 -16 L302 87 289 219 324 331 310 474 327 642 288 780 M644 -12 L645 125 620 273 634 376 597 523 607 662 595 780 M431 -16 L479 102 466 233 452 343 468 499 430 650 461 779" />
+        </g>
+        <polyline id="boundary-casing" fill="none" stroke="#111820" stroke-width="16" stroke-linejoin="round" />
+        <polyline id="boundary" fill="none" stroke="#fff2cc" stroke-width="7" stroke-linejoin="round" />
+        <g id="home">
+          <circle r="31" fill="#fff" stroke="#111820" stroke-width="6" />
+          <path fill="#111820" d="M-18 -2 L0 -17 18 -2 H13 V15 H4 V4 H-4 V15 H-13 V-2 Z" />
+          <rect x="-114" y="44" width="228" height="42" rx="12" fill="#101820" />
+          <text id="home-label" y="74" text-anchor="middle" fill="#fff" font-size="27" font-weight="700"></text>
+        </g>
+      </svg>
+      <div id="label-a" class="label region"></div>
+      <div id="label-b" class="label region"></div>
+    </div>
+    <div id="caption" class="label"></div>
+  </div>
+</div>
+<script>
+  const D = __DURATION__;
+  const d = JSON.parse(window.__hyperframes.getVariables().data || "{}");
+  const [a = {}, b = {}] = d.items || [];
+  const el = (id) => document.getElementById(id);
+  const disclaimer = "HYPOTHETICAL MAP — NOT REAL BOUNDARIES";
+  el("kicker").textContent = d.title || "Same address, different contest";
+  el("notice").textContent = d.note === disclaimer ? d.note : disclaimer;
+  el("label-a").textContent = a.label || "Constituency A";
+  el("label-b").textContent = b.label || "Constituency B";
+  el("home-label").textContent = "Same address";
+
+  // Two top-to-bottom paths with shared y stations yield a single crossing at the pin.
+  const inRange = (v, lo, hi) => Number.isFinite(v) && v >= lo && v <= hi;
+  const validPath = (path) => Array.isArray(path) && path.length >= 2 &&
+    path.every((p, i) => Array.isArray(p) && inRange(p[0], 275, 661) &&
+      inRange(p[1], 0, 760) && (i === 0 || p[1] > path[i - 1][1])) &&
+    path[0][1] === 0 && path[path.length - 1][1] === 760;
+  function xAt(path, y) {
+    const i = path.findIndex((p) => p[1] >= y);
+    const [x0, y0] = path[i - 1], [x1, y1] = path[i];
+    return x0 + (x1 - x0) * (y - y0) / (y1 - y0);
+  }
+  let { home, boundary: before } = a;
+  let after = b.boundary;
+  if (!Array.isArray(home) || !inRange(home[0], 275, 661) || !inRange(home[1], 230, 620) ||
+      !validPath(before) || !validPath(after) || before.length !== after.length ||
+      !before.every(([x, y], i) => y === after[i][1] && x > after[i][0]) ||
+      !(xAt(after, home[1]) < home[0] && home[0] < xAt(before, home[1]))) {
+    home = [468, 390];
+    before = [[550, 0], [605, 180], [543, 360], [589, 555], [525, 760]];
+    after = [[365, 0], [415, 180], [353, 360], [400, 555], [335, 760]];
+  }
+  el("home").setAttribute("transform", `translate(${home[0]} ${home[1]})`);
+
+  const copy = [
+    ["Before redraw", `This address votes in ${a.display || "Contest A"}.`],
+    ["Boundary moving", "The boundary moves. The address stays put."],
+    ["After redraw", `Same address. Now votes in ${b.display || "Contest B"}.`],
+  ];
+  const phase = el("phase"), caption = el("caption");
+  const fill = el("region-a"), line = el("boundary"), casing = el("boundary-casing");
+  const motion = { progress: 0 };
+  let lastPhase = -1;
+  function draw() {
+    const p = motion.progress;
+    const points = before.map(([x, y], i) => `${x + p * (after[i][0] - x)},${y}`).join(" ");
+    // A's moving fill exposes B underneath; the stroke uses the very same edge.
+    fill.setAttribute("points", `0,0 ${points} 0,760`);
+    line.setAttribute("points", points);
+    casing.setAttribute("points", points);
+    const next = p <= 0 ? 0 : p >= 1 ? 2 : 1;
+    if (next !== lastPhase) {
+      [phase.textContent, caption.textContent] = copy[next];
+      lastPhase = next;
+    }
+  }
+  draw();
+
+  // Keep the 2s / 2s / 2s storyboard, compressing it only on shorter beats.
+  const unit = Math.min(1, D / 6, (Number(d.duration) > 0 ? Number(d.duration) : D) / 6);
+  const tl = gsap.timeline({ paused: true });
+  tl.to(motion, { progress: 1, duration: 2 * unit, ease: "power1.inOut", onUpdate: draw }, 2 * unit);
+  tl.set({}, {}, D);
+  window.__timelines = window.__timelines || {};
+  window.__timelines["main"] = tl;
+</script>
+</body>
+</html>
--- /dev/null
+++ b/shorts/graphics/web/templates/hypothetical_constituency_boundary/template.json
@@ -0,0 +1,17 @@
+{
+  "purpose": "An explicitly hypothetical map shows a constituency boundary moving across a fixed home pin, putting the same address in a different contest.",
+  "use_when": "Explain a parliamentary boundary redraw without real addresses, geography or constituency names. Supply two items in before/after order, with fictional constituency labels and contest names in display. Keep value at 1 for each item for the fallback (one address, not vote totals). Optional custom geometry: home [x,y] on the first item and boundary [[x,y],...] on both items, in a 936x760 panel. Use the same strictly increasing y coordinates from 0 to 760 on both paths, x from 275 to 661, and a home y from 230 to 620. The before path must be to the right of the after path at every vertex and the paths must straddle the home at its y coordinate. Otherwise the graphic uses its built-in fictional geometry.",
+  "item_fields": ["label", "display"],
+  "min_items": 2,
+  "max_items": 2,
+  "numeric": false,
+  "fallback": "compare",
+  "example": {
+    "title": "Same address, different contest",
+    "note": "HYPOTHETICAL MAP — NOT REAL BOUNDARIES",
+    "items": [
+      {"label": "Constituency A", "display": "Contest A", "value": 1, "home": [468, 390], "boundary": [[550, 0], [605, 180], [543, 360], [589, 555], [525, 760]]},
+      {"label": "Constituency B", "display": "Contest B", "value": 1, "boundary": [[365, 0], [415, 180], [353, 360], [400, 555], [335, 760]]}
+    ]
+  }
+}
--- /dev/null
+++ b/tests/test_evolved_hypothetical_constituency_boundary.py
@@ -0,0 +1,15 @@
+import unittest
+from unittest.mock import patch
+
+from shorts.graphics import generated
+from shorts.graphics.generated import web
+
+
+class HypotheticalConstituencyBoundaryTest(unittest.TestCase):
+    def test_registered_example_validates_without_web_lane(self):
+        generated.reload()
+        name = "hypothetical_constituency_boundary"
+        self.assertIn(name, generated.TEMPLATES)
+        template = generated.TEMPLATES[name]
+        with patch.object(web.web_render, "available", return_value=False):
+            self.assertEqual(template.problems(template.example), [])
```

Apply with `python -m shorts.studio patch apply patch-20261130-132044-2fa3` (re-runs the suite and rolls back on failure).
