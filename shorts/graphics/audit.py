"""Design audit: draws each beat's graphics and reports anything that breaks the design-system rules."""
from PIL import Image, ImageChops, ImageStat

from ..design import (CAPTION_POSITIONS, FPS, H, SAFE_BOX, SECTION_STYLES, SECTIONS, W, read_time,
                      section_for)

SAMPLES = (0.12, 0.3, 0.5, 0.7, 0.9)
EDGE_SLACK = 8            # px: drop shadows and anti-aliasing may graze the box
SOLID = 200               # alpha at or above which a pixel counts as content (shadows stay below)


def _bbox(canvas):
    return canvas.getchannel("A").point(lambda v: 255 if v >= SOLID else 0).getbbox()


def _overlap(first, second):
    a = first.getchannel("A").point(lambda v: 255 if v >= SOLID else 0)
    b = second.getchannel("A").point(lambda v: 255 if v >= SOLID else 0)
    return ImageChops.multiply(a, b).getbbox()


def frame_difference(first, last):
    """Mean absolute RGB difference between loop boundary frames, on a 0-255 scale."""
    if first.size != last.size:
        raise ValueError(f"loop boundary frames differ in size: {first.size} vs {last.size}")
    return sum(ImageStat.Stat(ImageChops.difference(first.convert("RGB"), last.convert("RGB"))).mean) / 3


def outside(box, safe=SAFE_BOX, slack=EDGE_SLACK):
    """Names of the safe-box edges `box` crosses."""
    left, top, right, bottom = box
    s_left, s_top, s_right, s_bottom = safe
    return [name for name, bad in (("left", left < s_left - slack), ("top", top < s_top - slack),
                                   ("right", right > s_right + slack), ("bottom", bottom > s_bottom + slack)) if bad]


def audit(graphics, timeline, beats):
    """[(beat index, message)]: elements outside the safe area, and on-screen text that is up too briefly."""
    problems = []
    clear = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for i, ((g, cap), tl, b) in enumerate(zip(graphics, timeline, beats)):
        section = b.get("section") or section_for(beat=b, index=i, total=len(beats))
        style = SECTION_STYLES.get(section)
        if section not in SECTIONS or style is None:
            problems.append((i, f"unknown or unstyled section {section!r}"))
            continue
        if style.get("caption_position") not in CAPTION_POSITIONS:
            problems.append((i, f"section {section!r} has an unknown caption position"))
            continue
        shown = getattr(g, "audit_text", None) or b.get("text") or (b.get("graphic") or {}).get("title") or ""
        if shown and tl["frames"] / FPS < read_time(shown):
            problems.append((i, f"on-screen text {shown!r} needs {read_time(shown):.1f}s, "
                                f"beat is {tl['frames'] / FPS:.1f}s"))
        scrim, g.dim = getattr(g, "dim", None), clear
        try:
            for x in SAMPLES:
                f = min(tl["frames"] - 1, int(tl["frames"] * x))
                graphic_layer = clear.copy()
                g.draw(graphic_layer, f)
                canvas = graphic_layer.copy()
                caption_layer = clear.copy()
                if cap:
                    cap.draw(caption_layer, cap.state(f / FPS))
                    canvas.alpha_composite(caption_layer)
                    if style["caption_policy"] == "avoid_collision" and _overlap(graphic_layer, caption_layer):
                        problems.append((i, f"caption overlaps the {section} graphic at {f / FPS:.1f}s"))
                        break
                for lt in getattr(g, "_lower_thirds", []):
                    lt.draw(canvas, lt.state(f / FPS))
                box = _bbox(canvas)
                edges = outside(box) if box else []
                if edges:
                    problems.append((i, f"{'/'.join(edges)} outside the safe area at {f / FPS:.1f}s: {box}"))
                    break
                if section == "hook" and shown and x == 0.3 and not _bbox(graphic_layer):
                    problems.append((i, "hook text is not visible by 0.3s"))
                    break
        finally:
            g.dim = scrim
    return problems
