"""Side by side: the user's reference picture and the model's render, for the design loop ("does it look like it?")."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

GAP, PAD, LABEL = 24, 24, 44  # px between the pictures, around them, and the label row under them
BG, INK = (255, 255, 255), (20, 33, 58)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    from importlib import resources

    try:
        ttf = resources.files("kitsmith.brand").joinpath("PlusJakartaSans-subset.ttf")
        with resources.as_file(ttf) as f:
            font = ImageFont.truetype(str(f), size)
            try:
                font.set_variation_by_axes([700])
            except Exception:  # a font without a weight axis: keep its default
                pass
            return font
    except Exception:
        return ImageFont.load_default()


def _on_white(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    out = Image.new("RGBA", im.size, BG + (255,))
    out.alpha_composite(im)
    return out.convert("RGB")


def _trim(im: Image.Image) -> Image.Image:
    """Cut away the plain margin around a picture (the colour of its corner: white, or a render's backdrop)."""
    from PIL import ImageChops

    back = Image.new("RGB", im.size, im.getpixel((0, 0)))  # type: ignore[arg-type]
    diff = ImageChops.difference(im, back).convert("L").point([0] * 13 + [255] * 243)
    box = diff.getbbox()
    return im.crop(box) if box else im


def side_by_side(reference: Path, render: Path, out: Path, height: int = 520,
                 labels: tuple[str, str] = ("Your picture", "The model")) -> Path:
    """Both pictures scaled to the same height on a white sheet, each with its label underneath."""
    pics = []
    for p in (reference, render):
        with Image.open(p) as im:
            im = _on_white(im)
            if p == render:  # only the render has a backdrop to cut; the user's picture stays whole
                im = _trim(im)
            # pixel art blown up stays sharp; anything else is scaled smoothly
            how = Image.Resampling.NEAREST if height >= 2 * im.height else Image.Resampling.LANCZOS
            pics.append(im.resize((max(1, round(im.width * height / im.height)), height), how))
    w = PAD * 2 + GAP + sum(p.width for p in pics)
    sheet = Image.new("RGB", (w, PAD * 2 + height + LABEL), BG)
    draw = ImageDraw.Draw(sheet)
    font = _font(26)
    x = PAD
    for im, text in zip(pics, labels, strict=True):
        sheet.paste(im, (x, PAD))
        tw = draw.textlength(text, font=font)
        draw.text((x + (im.width - tw) / 2, PAD + height + 10), text, fill=INK, font=font)
        x += im.width + GAP
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out
