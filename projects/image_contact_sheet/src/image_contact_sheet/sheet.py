import warnings
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

SUPPORTED_SUFFIXES = {".jpeg", ".jpg", ".png", ".webp"}
THUMBNAIL_WIDTH = 200
THUMBNAIL_HEIGHT = 140
LABEL_HEIGHT = 30
GUTTER = 12
MAX_IMAGES = 400


@dataclass(frozen=True)
class ContactSheet:
    image: Image.Image | None
    count: int
    skipped: tuple[tuple[str, str], ...]


def _thumbnail(path: Path) -> Image.Image:
    with warnings.catch_warnings(), path.open("rb") as source:
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(source, formats=["JPEG", "PNG", "WEBP"]) as photo:
            ImageOps.exif_transpose(photo, in_place=True)
            with photo.convert("RGBA") as pixels:
                pixels.thumbnail(
                    (THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT), Image.Resampling.LANCZOS
                )
                return pixels.copy()


def _draw_label(draw: ImageDraw.ImageDraw, x: int, y: int, name: str) -> None:
    label = "".join(char if char.isprintable() else "?" for char in name)
    max_width = THUMBNAIL_WIDTH - 16
    if draw.textlength(label) > max_width:
        while draw.textlength(label + "…") > max_width:
            label = label[:-1]
        label += "…"
    draw.text((x + THUMBNAIL_WIDTH // 2, y), label, fill="#232933", anchor="mm")


def build_contact_sheet(directory: Path, columns: int = 4) -> ContactSheet:
    """Decode supported images, then place the readable thumbnails in a compact grid."""
    if not 1 <= columns <= 12:
        raise ValueError("Columns must be between 1 and 12.")

    files = sorted(directory.iterdir(), key=lambda path: (path.name.casefold(), path.name))
    thumbnails: list[tuple[str, Image.Image]] = []
    skipped: list[tuple[str, str]] = []
    for path in files:
        if path.suffix.lower() not in SUPPORTED_SUFFIXES or not path.is_file():
            continue
        try:
            thumbnail = _thumbnail(path)
        except (
            OSError, ValueError, SyntaxError,
            Image.DecompressionBombWarning, Image.DecompressionBombError,
        ) as error:
            skipped.append((path.name, str(error)))
            continue
        thumbnails.append((path.name, thumbnail))
        if len(thumbnails) > MAX_IMAGES:
            raise ValueError(f"A sheet can include up to {MAX_IMAGES} images.")

    count = len(thumbnails)
    if not count:
        return ContactSheet(None, 0, tuple(skipped))

    columns = min(columns, count)
    rows = (count + columns - 1) // columns
    tile_height = THUMBNAIL_HEIGHT + LABEL_HEIGHT
    width = GUTTER + columns * (THUMBNAIL_WIDTH + GUTTER)
    height = GUTTER + rows * (tile_height + GUTTER)
    sheet = Image.new("RGB", (width, height), "#e7eaf0")
    draw = ImageDraw.Draw(sheet)
    draw.font = ImageFont.load_default(size=14)

    for index, (name, thumbnail) in enumerate(thumbnails):
        row, column = divmod(index, columns)
        x = GUTTER + column * (THUMBNAIL_WIDTH + GUTTER)
        y = GUTTER + row * (tile_height + GUTTER)
        draw.rectangle((x, y, x + THUMBNAIL_WIDTH - 1, y + tile_height - 1), fill="white")
        left = x + (THUMBNAIL_WIDTH - thumbnail.width) // 2
        top = y + (THUMBNAIL_HEIGHT - thumbnail.height) // 2
        sheet.paste(thumbnail, (left, top), thumbnail)
        _draw_label(draw, x, y + THUMBNAIL_HEIGHT + LABEL_HEIGHT // 2, name)
        thumbnail.close()

    return ContactSheet(sheet, count, tuple(skipped))
