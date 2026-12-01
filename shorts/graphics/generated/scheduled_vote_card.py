"""A static card for a single scheduled vote, not a vote result."""
from ...core import ACCENT, GREY, WHITE, font
from ..text import text_img
from . import register
from .base import Template

# Use the timeline's text column, leaving the sequence-marker gutter empty.
LEFT, RIGHT = 200, 1008


@register
class ScheduledVoteCard(Template):
    name = 'scheduled_vote_card'
    purpose = 'a static Scheduled card with one event title, date, time and source (note)'
    use_when = 'the narrator gives the scheduled date and time of a vote, not its result'
    item_fields = ('label', 'when', 'display')
    example = {
        'template': 'scheduled_vote_card',
        'note': 'The Times of India',
        'items': [{'label': 'Lok Sabha vote', 'when': 'December 1, 2026', 'display': '4 p.m.'}],
    }

    @classmethod
    def problems(cls, spec, vo=''):
        out = super().problems(spec, vo)
        source = spec.get('note')
        if not isinstance(source, str) or not source.strip():
            out.append('scheduled_vote_card needs a source name in note')
        elif len(source.strip()) > 80:
            out.append('scheduled_vote_card source name is longer than 80 characters')
        for item in spec.get('items') or []:
            for field, limit in (('label', None), ('when', 40), ('display', 24)):
                value = item.get(field, '')
                if not isinstance(value, str):
                    out.append(f'scheduled_vote_card {field} must be text')
                elif limit is not None and len(value.strip()) > limit:
                    out.append(f'scheduled_vote_card {field} is longer than {limit} characters')
        return out

    def setup(self):
        item = self.items[0]
        self.lines = []
        for text, weight, size, color, tracking, y in (
            ('Scheduled', 'bold', 50, ACCENT, 0, 332),
            (item['label'], 'bold', 82, WHITE, 0, 440),
            (item['when'].upper(), 'bold', 64, ACCENT, 2, 625),
            (item['display'], 'bold', 96, WHITE, 0, 750),
            ('Source: ' + self.spec['note'].strip(), 'regular', 34, GREY, 0, 950),
        ):
            text = ' '.join(text.split())
            while True:
                image, _ = text_img(text, font(weight, size), color, tracking=tracking)
                bounds = image.getchannel('A').getbbox()
                if bounds is None:
                    break
                width = bounds[2] - bounds[0]
                if width <= RIGHT - LEFT:
                    self.lines.append((image.crop(bounds), (LEFT, y)))
                    break
                size = max(1, min(size - 1, size * (RIGHT - LEFT) // width))

    def settled(self):
        return 0.0

    def frame_state(self, f):
        # The first and last frames are identical; bypass the usual fade-out.
        return ('still', 0)

    def draw(self, canvas, f):
        for image, position in self.lines:
            canvas.alpha_composite(image, position)
