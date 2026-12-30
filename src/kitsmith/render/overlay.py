"""Manual overlay drawn on top of any render: pointer arrows on new parts, outlines on hidden bricks."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ARROW_COLOUR = (222, 0, 16)
ARROW_DARK = (17, 17, 17)  # over red / orange / brown parts the red arrow gets lost (fountain, step 91)


def _pick_colour(img: Image.Image, at: tuple[float, float]) -> tuple[int, int, int]:
    r, g, b = img.convert("RGB").getpixel((int(at[0]), int(at[1])))  # type: ignore[misc]
    return ARROW_DARK if r > 150 and r > g + 50 and r > b + 50 else ARROW_COLOUR


def draw_pointer(png: Path, at: tuple[float, float], out: Path | None = None, length: int = 70) -> Path:
    """Arrow whose tip sits at `at`, coming in from the upper right."""
    img = Image.open(png)
    img = img.convert("RGBA" if "A" in img.getbands() else "RGB")  # a see-through picture stays see-through
    colour = _pick_colour(img, at)
    d = ImageDraw.Draw(img)
    x, y = at
    d.line([(x + length, y - length), (x + 8, y - 8)], fill=colour, width=9)
    d.polygon([(x, y), (x + 30, y - 6), (x + 6, y - 30)], fill=colour)
    out = Path(out or png)
    img.save(out)
    return out


def outline_boxes(png: Path, boxes: list[tuple[float, float, float, float]], out: Path | None = None) -> Path:
    """Dashed outline around hidden parts (pixel boxes x0, y0, x1, y1): white dashes on a dark edge, so they read on
    bricks and on a light page alike."""
    img = Image.open(png)
    img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
    d = ImageDraw.Draw(img)
    for x0, y0, x1, y1 in boxes:
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            n = max(1, int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) // 8))
            for k in range(0, n, 2):
                p = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                q = (a[0] + (b[0] - a[0]) * (k + 1) / n, a[1] + (b[1] - a[1]) * (k + 1) / n)
                d.line([p, q], fill=(20, 33, 58), width=5)
                d.line([p, q], fill=(255, 255, 255), width=3)
    out = Path(out or png)
    img.save(out)
    return out


def content_box(png: Path, margin: int = 0) -> tuple[int, int, int, int]:
    """Pixel box (x0, y0, x1, y1) around everything that isn't background (the most common colour), grown by
    `margin` and kept inside the image. A see-through picture is measured by its alpha."""
    src = Image.open(png)
    lo = src.getchannel("A").getextrema()[0] if "A" in src.getbands() else 255
    if isinstance(lo, int) and lo < 255:
        box = src.getchannel("A").point([0] * 9 + [255] * 247).getbbox()  # alpha above 8 counts as drawn
        img = src
    else:
        img = src.convert("RGB")
        bg = max(img.getcolors(img.width * img.height) or [(0, (0, 0, 0))])[1]
        box = ImageChops.difference(img, Image.new("RGB", img.size, bg)).getbbox()
    if box is None:
        return (0, 0, img.width, img.height)
    x0, y0, x1, y1 = box
    return (max(x0 - margin, 0), max(y0 - margin, 0), min(x1 + margin, img.width), min(y1 + margin, img.height))


def crop(png: Path, box: tuple[int, int, int, int]) -> Path:
    """Crop the picture in place."""
    Image.open(png).crop(box).save(png)
    return png


def pointer_targets(points: list[tuple[float, float]], near: float = 150) -> list[tuple[float, float]]:
    """One pointer per group of new parts that sit together on screen (within `near` px of each other, chained),
    aimed at the part nearest the group's middle. A part on its own keeps its own pointer."""
    groups: list[list[tuple[float, float]]] = []
    for p in points:
        hits = [g for g in groups if any(abs(p[0] - q[0]) <= near and abs(p[1] - q[1]) <= near for q in g)]
        merged = [p] + [q for g in hits for q in g]
        groups = [g for g in groups if g not in hits] + [merged]
    out = []
    for g in groups:
        cx, cy = sum(x for x, _ in g) / len(g), sum(y for _, y in g) / len(g)
        out.append(min(g, key=lambda q: (q[0] - cx) ** 2 + (q[1] - cy) ** 2))
    return sorted(out, key=points.index)
