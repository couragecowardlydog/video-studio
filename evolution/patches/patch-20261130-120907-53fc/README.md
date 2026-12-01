# patch-20261130-120907-53fc: failed

**Proposal:** `evolution/decisions/cart_total_scenarios.md`  
**Summary:** Add the registered Pillow template and an offline regression test. The nine-second graphic reveals three cumulative cart scenarios at 1, 3, and 5 seconds, with the national-evidence disclaimer visible throughout. The previous focused tests passed, but the full suite reported a separate scout test with an empty registry fixture; this patch does not change scout behavior, and the full suite has not been verified.  
**Root cause:** The generated-graphics registry has no qualitative before-and-after cart template. The existing compare template requires numeric values and sizes its bars to imply magnitude.  
**Risk:** low  
**Cost:** $0.1683

- attempt 2: the full test suite fails with the fix
- attempt 4: the full test suite fails with the fix

## Diff

```diff
--- /dev/null
+++ b/shorts/graphics/generated/cart_total_scenarios.py
@@ -0,0 +1,138 @@
+"""Qualitative before/after carts; the flat item `display` field selects icons, not text."""
+from PIL import Image, ImageDraw
+
+from ...core import ACCENT, FPS, GREY, MARGIN_X, TEXT_W, WHITE, font
+from ..text import wrap
+from . import register
+from .base import Template
+
+TITLE = 'Three ways a cart total can rise'
+DISCLAIMER = 'Illustrations only—not evidence of what happened nationally.'
+LABELS = ('Add an item', 'Same items cost more', 'Choose a pricier model')
+DEFAULT_ICONS = ('backpack > backpack, bottle', 'headphones > headphones',
+                 'headphones > premium headphones')
+ICONS = ('backpack', 'bottle', 'headphones', 'premium headphones')
+
+
+def _parse_icons(index, display):
+    text = display or DEFAULT_ICONS[index]
+    if not isinstance(text, str) or text.count('>') != 1:
+        return None
+    before, after = (tuple(icon.strip() for icon in side.split(',')) for side in text.split('>'))
+    if not all(icon in ICONS for icon in before + after):
+        return None
+    if index == 0:
+        valid = len(before) == 1 and len(after) == 2 and before[0] == after[0] != after[1]
+    elif index == 1:
+        valid = len(before) == 1 and before == after
+    else:
+        valid = before == ('headphones',) and after == ('premium headphones',)
+    return (before, after) if valid else None
+
+
+def _icon(d, name, x, y):
+    def box(left, top, right, bottom):
+        return (x + left, y + top, x + right, y + bottom)
+
+    if name == 'backpack':
+        d.rounded_rectangle(box(24, 3, 48, 24), 8, outline=WHITE, width=4)
+        d.rounded_rectangle(box(10, 15, 62, 69), 14, fill=ACCENT)
+        d.rounded_rectangle(box(19, 43, 53, 62), 6, outline=WHITE, width=3)
+    elif name == 'bottle':
+        d.rounded_rectangle(box(25, 3, 47, 18), 4, fill=WHITE)
+        d.rounded_rectangle(box(19, 15, 53, 69), 10, fill=ACCENT)
+        d.rectangle(box(19, 35, 53, 49), fill=WHITE)
+    else:
+        premium = name == 'premium headphones'
+        color = ACCENT if premium else WHITE
+        d.arc(box(9, 6, 63, 61), 180, 360, fill=color, width=7)
+        for left in (7, 48):
+            d.rounded_rectangle(box(left, 32, left + 17, 63), 6, fill=color)
+        if premium:
+            d.arc(box(17, 14, 55, 52), 200, 340, fill=WHITE, width=3)
+
+
+def _text(d, text, x, y, weight, size, color, width=TEXT_W):
+    # Bound editable headings to two lines without cutting off words or glyphs.
+    while True:
+        face = font(weight, size)
+        lines = wrap(' '.join(text.split()), face, width)
+        if len(lines) <= 2 and all(d.textlength(line, font=face) <= width for line in lines):
+            break
+        size -= 2
+    for i, line in enumerate(lines):
+        d.text((x, y + i * (size + 8)), line, font=face, fill=color, anchor='lt')
+
+
+def _row(label, icons, index):
+    layer = Image.new('RGBA', (TEXT_W + 1, 270))
+    d = ImageDraw.Draw(layer)
+    _text(d, label, 0, 0, 'medium', 44, WHITE)
+    gap = 44
+    width = (TEXT_W - gap) // 2
+    for side, products in enumerate(icons):
+        x = side * (width + gap)
+        d.rounded_rectangle((x, 104, x + width, 267), 18,
+                            fill=(255, 255, 255, 26), outline=(255, 255, 255, 100), width=2)
+        _text(d, ('Before', 'After')[side], x + 22, 118, 'medium', 30, WHITE, width - 44)
+        for slot, product in enumerate(products):
+            _icon(d, product, x + 24 + 92 * slot, 155)
+        tag = (('', ''), ('', 'Higher price'), ('Standard model', 'Pricier model'))[index][side]
+        if tag:
+            _text(d, tag, x + 22, 231, 'medium', 26, WHITE, width - 44)
+    return layer
+
+
+@register
+class CartTotalScenarios(Template):
+    name = 'cart_total_scenarios'
+    purpose = ('three illustrative before/after carts: add an item, same items cost more, '
+               'choose a pricier model; no prices, quantity labels, or national inference')
+    use_when = ('the narration explains these three possibilities in that order; edit title and '
+                'labels, and optionally use display for icon choices as in the example '
+                '(backpack, bottle, headphones, premium headphones)')
+    item_fields = ('label',)
+    min_items = max_items = 3
+    example = {'template': name, 'title': TITLE,
+               'items': [{'label': label, 'display': icons} for label, icons in zip(LABELS, DEFAULT_ICONS)]}
+
+    @classmethod
+    def problems(cls, spec, vo=''):
+        items = spec.get('items') or []
+        if not isinstance(spec.get('title', ''), str):
+            return ['title must be text']
+        if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
+            return ['cart_total_scenarios needs an items list of objects']
+        out = super().problems(spec, vo)
+        for index, item in enumerate(items[:3]):
+            if not isinstance(item.get('label'), str):
+                out.append(f'item {index} label must be text')
+            if _parse_icons(index, item.get('display', '')) is None:
+                out.append(f'item {index} display must depict its scenario, e.g. {DEFAULT_ICONS[index]!r}')
+        return out
+
+    def setup(self):
+        # Preserve the requested timing at nine seconds; compress only for shorter beats.
+        scale = min(self.duration, 9.0) / 9.0
+        self.reveals = tuple(seconds * scale for seconds in (1, 3, 5))
+        self.header = Image.new('RGBA', (TEXT_W + 1, 200))
+        d = ImageDraw.Draw(self.header)
+        d.rectangle((0, 0, 96, 7), fill=ACCENT)
+        _text(d, self.spec.get('title') or TITLE, 0, 32, 'bold', 56, WHITE)
+        self.footer = Image.new('RGBA', (TEXT_W + 1, 120))
+        _text(ImageDraw.Draw(self.footer), DISCLAIMER, 0, 0, 'regular', 30, GREY)
+        self.rows = [_row(item['label'], _parse_icons(i, item.get('display', '')), i)
+                     for i, item in enumerate(self.items)]
+
+    def settled(self):
+        return self.reveals[-1]
+
+    def frame_state(self, f):
+        return ('rows', sum(f / FPS >= t for t in self.reveals))
+
+    def draw(self, canvas, f):
+        _, visible = self.frame_state(f)
+        canvas.alpha_composite(self.header, (MARGIN_X, 300))
+        canvas.alpha_composite(self.footer, (MARGIN_X, 1480))
+        for i, row in enumerate(self.rows[:visible]):
+            canvas.alpha_composite(row, (MARGIN_X, 510 + 300 * i))
--- /dev/null
+++ b/tests/test_evolved_cart_total_scenarios.py
@@ -0,0 +1,56 @@
+import copy
+import unittest
+
+from PIL import Image, ImageChops
+
+from shorts.core import FPS
+from shorts.graphics.generated import TEMPLATES, build, catalog, problems
+
+
+class CartTotalScenariosTest(unittest.TestCase):
+    def setUp(self):
+        self.spec = copy.deepcopy(TEMPLATES['cart_total_scenarios'].example)
+
+    def test_catalogue_example_and_editable_icons(self):
+        entry = next(e for e in catalog() if e['template'] == 'cart_total_scenarios')
+        self.assertEqual(entry['example'], self.spec)
+        self.assertEqual(problems(self.spec), [])
+        self.spec['title'] = 'Why a cart can cost more'
+        self.spec['items'][0].update(label='Put something else in the cart',
+                                     display='bottle > bottle, backpack')
+        self.assertEqual(problems(self.spec), [])
+        self.spec['items'][1]['display'] = 'headphones > premium headphones'
+        self.assertTrue(problems(self.spec))
+        self.spec['items'][1]['display'] = 'headphones > headphones'
+        self.spec['items'][2]['display'] = '$25 > $50'
+        self.assertTrue(problems(self.spec))
+        self.spec['items'].pop()
+        self.assertTrue(problems(self.spec))
+
+    def test_reveals_render_and_disclaimer_stays_visible(self):
+        graphic = build({'graphic': self.spec}, 9 * FPS)
+        for seconds, rows in ((0, 0), (1, 1), (3, 2), (5, 3)):
+            frame = seconds * FPS
+            self.assertEqual(graphic.frame_state(frame), ('rows', rows))
+            if frame:
+                self.assertEqual(graphic.frame_state(frame - 1), ('rows', rows - 1))
+        self.assertEqual(graphic.frame_state(7 * FPS), graphic.frame_state(9 * FPS - 1))
+
+        def render(frame):
+            canvas = Image.new('RGBA', (1080, 1920))
+            graphic.draw(canvas, frame)
+            return canvas.getchannel('A')
+
+        opening, closing = render(0), render(9 * FPS - 1)
+        footer = (0, 1480, 1080, 1600)
+        self.assertIsNotNone(opening.crop(footer).getbbox())
+        self.assertIsNone(ImageChops.difference(opening.crop(footer), closing.crop(footer)).getbbox())
+        self.assertIsNotNone(opening.crop((0, 300, 1080, 500)).getbbox())
+        for top in (510, 810, 1110):
+            band = (0, top, 1080, top + 270)
+            self.assertIsNone(opening.crop(band).getbbox())
+            self.assertIsNotNone(closing.crop(band).getbbox())
+
+    def test_shorter_beat_still_reveals_all_three_rows(self):
+        graphic = build({'graphic': self.spec}, 3 * FPS)
+        self.assertEqual(graphic.frame_state(3 * FPS - 1), ('rows', 3))
```
