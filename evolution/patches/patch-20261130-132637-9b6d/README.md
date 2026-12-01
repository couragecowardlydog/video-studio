# patch-20261130-132637-9b6d: validated

**Proposal:** `evolution/decisions/scheduled_vote_card.md`  
**Summary:** Add a reusable Pillow card that shows the Lok Sabha vote as scheduled for December 1, 2026, at 4 p.m., with attribution to The Times of India. The complete card holds from the first frame to the last, without timeline markers or result indicators. Offline regression tests are included but were not run here.  
**Root cause:** The generated graphics registry has no single-event scheduling template. The existing timeline requires multiple items and adds sequence markers and animation.  
**Risk:** low  
**Cost:** $0.0459

- attempt 2: validated

## Diff

```diff
--- /dev/null
+++ b/shorts/graphics/generated/scheduled_vote_card.py
@@ -0,0 +1,71 @@
+"""A static card for a single scheduled vote, not a vote result."""
+from ...core import ACCENT, GREY, WHITE, font
+from ..text import text_img
+from . import register
+from .base import Template
+
+# Use the timeline's text column, leaving the sequence-marker gutter empty.
+LEFT, RIGHT = 200, 1008
+
+
+@register
+class ScheduledVoteCard(Template):
+    name = 'scheduled_vote_card'
+    purpose = 'a static Scheduled card with one event title, date, time and source (note)'
+    use_when = 'the narrator gives the scheduled date and time of a vote, not its result'
+    item_fields = ('label', 'when', 'display')
+    example = {
+        'template': 'scheduled_vote_card',
+        'note': 'The Times of India',
+        'items': [{'label': 'Lok Sabha vote', 'when': 'December 1, 2026', 'display': '4 p.m.'}],
+    }
+
+    @classmethod
+    def problems(cls, spec, vo=''):
+        out = super().problems(spec, vo)
+        source = spec.get('note')
+        if not isinstance(source, str) or not source.strip():
+            out.append('scheduled_vote_card needs a source name in note')
+        elif len(source.strip()) > 80:
+            out.append('scheduled_vote_card source name is longer than 80 characters')
+        for item in spec.get('items') or []:
+            for field, limit in (('label', None), ('when', 40), ('display', 24)):
+                value = item.get(field, '')
+                if not isinstance(value, str):
+                    out.append(f'scheduled_vote_card {field} must be text')
+                elif limit is not None and len(value.strip()) > limit:
+                    out.append(f'scheduled_vote_card {field} is longer than {limit} characters')
+        return out
+
+    def setup(self):
+        item = self.items[0]
+        self.lines = []
+        for text, weight, size, color, tracking, y in (
+            ('Scheduled', 'bold', 50, ACCENT, 0, 332),
+            (item['label'], 'bold', 82, WHITE, 0, 440),
+            (item['when'].upper(), 'bold', 64, ACCENT, 2, 625),
+            (item['display'], 'bold', 96, WHITE, 0, 750),
+            ('Source: ' + self.spec['note'].strip(), 'regular', 34, GREY, 0, 950),
+        ):
+            text = ' '.join(text.split())
+            while True:
+                image, _ = text_img(text, font(weight, size), color, tracking=tracking)
+                bounds = image.getchannel('A').getbbox()
+                if bounds is None:
+                    break
+                width = bounds[2] - bounds[0]
+                if width <= RIGHT - LEFT:
+                    self.lines.append((image.crop(bounds), (LEFT, y)))
+                    break
+                size = max(1, min(size - 1, size * (RIGHT - LEFT) // width))
+
+    def settled(self):
+        return 0.0
+
+    def frame_state(self, f):
+        # The first and last frames are identical; bypass the usual fade-out.
+        return ('still', 0)
+
+    def draw(self, canvas, f):
+        for image, position in self.lines:
+            canvas.alpha_composite(image, position)
--- /dev/null
+++ b/tests/test_evolved_scheduled_vote_card.py
@@ -0,0 +1,55 @@
+import unittest
+from unittest.mock import patch
+
+from PIL import Image
+
+from shorts.core import FPS
+from shorts.graphics.generated import build, catalog, problems
+from shorts.graphics.text import text_img
+
+
+class ScheduledVoteCardTests(unittest.TestCase):
+    def setUp(self):
+        self.spec = {
+            'template': 'scheduled_vote_card',
+            'note': 'The Times of India',
+            'items': [{'label': 'Lok Sabha vote', 'when': 'December 1, 2026', 'display': '4 p.m.'}],
+        }
+
+    def test_registry_builds_a_full_card_that_holds_for_four_seconds(self):
+        self.assertIn('scheduled_vote_card', {entry['template'] for entry in catalog()})
+        self.assertEqual(problems(self.spec), [])
+        frames = 4 * FPS
+        with patch('shorts.graphics.generated.scheduled_vote_card.text_img', wraps=text_img) as render_text:
+            card = build({'graphic': self.spec}, frames)
+            self.assertEqual([call.args[0] for call in render_text.call_args_list], [
+                'Scheduled', 'Lok Sabha vote', 'DECEMBER 1, 2026', '4 p.m.', 'Source: The Times of India',
+            ])
+
+        def render(frame):
+            canvas = Image.new('RGBA', (1080, 1920))
+            card.draw(canvas, frame)
+            return canvas
+
+        first = render(0)
+        alpha = first.getchannel('A')
+        left, top, right, bottom = alpha.getbbox()
+        self.assertGreaterEqual(left, 72)
+        self.assertGreaterEqual(top, 300)
+        self.assertLessEqual(right, 1008)
+        self.assertLessEqual(bottom, 1160)
+        for y0, y1 in ((300, 420), (420, 600), (600, 740), (740, 900), (900, 1160)):
+            self.assertIsNotNone(alpha.crop((0, y0, 1080, y1)).getbbox())
+        expected = first.tobytes()
+        for frame in (frames // 2, frames - 1):
+            self.assertEqual(card.frame_state(frame), card.frame_state(0))
+            self.assertTrue(render(frame).tobytes() == expected)
+        self.assertEqual(card.events, [])
+
+    def test_requires_one_event_with_title_date_time_and_source(self):
+        for field in ('label', 'when', 'display'):
+            with self.subTest(field=field):
+                item = {**self.spec['items'][0], field: None}
+                self.assertTrue(problems({**self.spec, 'items': [item]}))
+        self.assertTrue(problems({**self.spec, 'note': ' '}))
+        self.assertTrue(problems({**self.spec, 'items': self.spec['items'] * 2}))
```

Apply with `python -m shorts.studio patch apply patch-20261130-132637-9b6d` (re-runs the suite and rolls back on failure).
