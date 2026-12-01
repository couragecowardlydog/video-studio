# patch-20261130-131917-5e90: validated

**Proposal:** `evolution/decisions/illustrative_seat_share_grid.md`  
**Summary:** Add a 1080×1920 HyperFrames seat-share grid with three narration-timed reveals. The example shows 20 accent tiles, then 80 gray tiles, then the computed “20 of 100 seats = 20%,” with the disclaimer visible throughout the composition. An offline test covers registration and cue resolution; lint and rendering still need to run after apply.  
**Root cause:** The existing seat grid requires two increasing chamber snapshots. It cannot reveal a bloc, its fixed chamber total, and the resulting share on three independent narration cues.  
**Risk:** low  
**Cost:** $0.0884

- attempt 3: validated

## Diff

```diff
--- /dev/null
+++ b/shorts/graphics/web/templates/illustrative_seat_share_grid/index.html
@@ -0,0 +1,74 @@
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
+  #stats { display: grid; align-items: center; min-height: 60px; margin-bottom: 28px;
+           font-size: 48px; font-weight: 750; font-variant-numeric: tabular-nums; }
+  #stats > span { grid-area: 1 / 1; opacity: 0; }
+  #share { color: #64efd0; }
+  #grid { display: grid; grid-template-columns: repeat(10, minmax(0, 1fr));
+          grid-auto-rows: 44px; gap: 12px; }
+  .seat { border-radius: 8px; background: #626973; opacity: 0; }
+  .seat.hot { background: #64efd0; }
+</style>
+</head>
+<body>
+<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-width="__W__" data-height="__H__">
+  <div id="layer" class="clip" data-start="0" data-duration="__DURATION__" data-track-index="0">
+    <div id="board" hidden>
+      <p id="note"></p>
+      <h1 id="title"></h1>
+      <div id="stats"><span id="bloc"></span><span id="total"></span><span id="share"></span></div>
+      <div id="grid" aria-hidden="true"></div>
+    </div>
+  </div>
+</div>
+<script>
+  const D = __DURATION__;
+  const data = JSON.parse(window.__hyperframes.getVariables().data || "{}");
+  const tl = gsap.timeline({ paused: true });
+  const [bloc, chamber] = data.items || [];
+  const el = (id) => document.getElementById(id);
+
+  if (bloc && chamber) {
+    const seats = bloc.value, total = chamber.value;
+    const percent = Number((100 * seats / total).toFixed(2));
+    const count = `${seats} of ${total} seats`;
+    el("note").textContent = data.note || "";
+    el("title").textContent = data.title || "";
+    el("bloc").textContent = `${seats} ${seats === 1 ? "seat" : "seats"}`;
+    el("total").textContent = count;
+    el("share").textContent = `${count} = ${percent}%`;
+
+    const accent = [], neutral = [];
+    for (let i = 0; i < total; i++) {
+      const seat = document.createElement("span");
+      const hot = i < seats;
+      seat.className = hot ? "seat hot" : "seat";
+      (hot ? accent : neutral).push(seat);
+      el("grid").appendChild(seat);
+    }
+    el("board").hidden = false;
+
+    tl.set([el("bloc"), ...accent], { opacity: 1 }, bloc.at);
+    tl.set(el("bloc"), { opacity: 0 }, chamber.at);
+    tl.set([el("total"), ...neutral], { opacity: 1 }, chamber.at);
+    tl.set(el("total"), { opacity: 0 }, chamber.share_at);
+    tl.set(el("share"), { opacity: 1 }, chamber.share_at);
+  }
+
+  tl.set({}, {}, D);
+  window.__timelines = window.__timelines || {};
+  window.__timelines["main"] = tl;
+</script>
+</body>
+</html>
--- /dev/null
+++ b/shorts/graphics/web/templates/illustrative_seat_share_grid/prepare.py
@@ -0,0 +1,24 @@
+def prepare(tpl):
+    bloc, chamber = tpl.items
+    counts = (bloc["value"], chamber["value"])
+    if (any(isinstance(n, bool) or n not in range(1, 101) for n in counts)
+            or counts[0] > counts[1]):
+        raise ValueError("seat share needs whole counts with 1 <= bloc <= total <= 100")
+
+    # Resolve narration markers first; example offsets are only fallbacks.
+    # Keep late cues within the sampled frames and preserve reveal order.
+    last_frame = tpl.duration * max(0, tpl.frames - 1) / max(1, tpl.frames)
+    scale = min(1.0, tpl.duration / 3)
+    bloc_at = max(0, min(last_frame, tpl.cue(bloc, bloc.get("at", 0.5 * scale))))
+    total_at = max(bloc_at, min(last_frame, tpl.cue(chamber, chamber.get("at", 1.5 * scale))))
+    share = {"cue": chamber.get("share_cue", "")}
+    share_at = max(total_at, min(last_frame, tpl.cue(share, chamber.get("share_at", 2.5 * scale))))
+
+    return {
+        "data": {
+            "note": "Hypothetical illustration — not actual Lok Sabha seats",
+            "items": [{**bloc, "at": bloc_at}, {**chamber, "at": total_at, "share_at": share_at}],
+        },
+        "assets": {},
+        "settled": share_at,
+    }
--- /dev/null
+++ b/shorts/graphics/web/templates/illustrative_seat_share_grid/template.json
@@ -0,0 +1,18 @@
+{
+  "purpose": "Reveal a hypothetical bloc, the rest of its fixed chamber, and the computed seat share on three narration cues. Keep the Lok Sabha illustration disclaimer visible throughout.",
+  "use_when": "Use for hypothetical seat shares, not actual Lok Sabha counts. Supply two items in order: bloc seats and total seats, with whole-number values satisfying 1 <= bloc <= total <= 100. Use cue on each item and share_cue on the total item for the spoken markers. Optional at and share_at values give fallback seconds into the beat when markers are unavailable. Give each item a label and a display string for the compare fallback.",
+  "item_fields": ["label", "value", "display"],
+  "min_items": 2,
+  "max_items": 2,
+  "numeric": true,
+  "fallback": "compare",
+  "example": {
+    "title": "A hypothetical seat share",
+    "note": "Hypothetical illustration — not actual Lok Sabha seats",
+    "highlight": 0,
+    "items": [
+      {"label": "Hypothetical bloc", "value": 20, "display": "20 seats", "cue": "twenty seats", "at": 0.5},
+      {"label": "Hypothetical chamber", "value": 100, "display": "100 seats", "cue": "out of one hundred", "at": 1.5, "share_cue": "twenty percent", "share_at": 2.5}
+    ]
+  }
+}
--- /dev/null
+++ b/tests/test_evolved_illustrative_seat_share_grid.py
@@ -0,0 +1,37 @@
+import unittest
+from unittest.mock import call, patch
+
+from shorts.graphics import generated
+from shorts.graphics.generated import web
+
+
+NAME = "illustrative_seat_share_grid"
+
+
+class IllustrativeSeatShareGridTest(unittest.TestCase):
+    def setUp(self):
+        generated.reload()
+
+    def test_registered_example_validates_without_web_lane(self):
+        self.assertIn(NAME, generated.TEMPLATES)
+        template = generated.TEMPLATES[NAME]
+        with patch.object(web.web_render, "available", return_value=False):
+            self.assertEqual(template.problems(template.example), [])
+
+    def test_narration_markers_override_example_times(self):
+        template = generated.TEMPLATES[NAME]
+        with patch.object(template, "setup"):
+            beat = template(template.example, 4 * web.FPS)
+        self.assertEqual(beat._prepare()["settled"], 2.5)
+
+        with patch.object(beat, "cue", side_effect=[0.7, 1.8, 2.9]) as cue:
+            ready = beat._prepare()
+        self.assertEqual(cue.call_args_list, [
+            call(beat.items[0], 0.5),
+            call(beat.items[1], 1.5),
+            call({"cue": "twenty percent"}, 2.5),
+        ])
+        bloc, total = ready["data"]["items"]
+        self.assertEqual((bloc["value"], total["value"]), (20, 100))
+        self.assertEqual((bloc["at"], total["at"], total["share_at"]), (0.7, 1.8, 2.9))
+        self.assertEqual(ready["settled"], 2.9)
```

Apply with `python -m shorts.studio patch apply patch-20261130-131917-5e90` (re-runs the suite and rolls back on failure).
