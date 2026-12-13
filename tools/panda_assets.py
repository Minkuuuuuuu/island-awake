#!/usr/bin/env python3
"""Shared/Panda.xcassets from the pictures in art/. Run it again after you change any picture.

    python3 -I tools/panda_assets.py          # needs Pillow

- Panda-<state>        ← art/pandas/<state>.png       as drawn; home widget and lock-screen card
- PandaRim-<state>     ← art/pandas-rim/<state>.png   with a light rim; the island (always black) and dark skies
- Ground-<season>      ← art/grounds/<season>.png     the square pixel floor of a season
- GroundStrip-<season> ← the same, one edge column cut off each side, four in a row, every other one
                         mirrored: the lock-screen card's floor without a visible seam at the joins
- SkySquare-<scene>    ← art/sky-square/<scene>.png   the home widget's sky (JPEG, drawn smooth)
- SkyWide-<scene>      ← art/sky-wide/<scene>.png     the lock-screen card's sky (JPEG, drawn smooth)
- Floor-<name>         ← art/floor-wide/<name>.png    the wide floors of night, christmas and
                         spring_festival, and the snow layer (pixel art, drawn without smoothing)

Sizes: a Live Activity may refuse to show images much larger than where they are drawn, so the pandas
are shrunk to at most PANDA_PX on a side (the biggest place is about 90 pt = 270 px on a 3x screen). The
season floors sit on a 4-pixel grid, so shrinking them by exactly 4 with nearest-neighbour loses nothing.
The skies were cut from JPEGs and are shrunk smoothly; everything else is drawn without interpolation.

A state with no picture of its own (calm, here) gets no image: Shared/Panda.swift borrows another
state's picture for it (PandaState.borrowed). Add a picture to both panda folders, run this again and
remove that state's line.
"""
import json
import shutil
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "art"
OUT = ROOT / "Shared" / "Panda.xcassets"
PANDA_PX = 288
GRID = 4
SKY_SQUARE_PX = 512
SKY_WIDE_PX = 1024
FLOOR_PX = 1280
STRIP_TILES = 4


def imageset(name: str, image: Image.Image, jpeg: bool = False) -> None:
    folder = OUT / f"{name}.imageset"
    folder.mkdir(parents=True)
    filename = f"{name}.jpg" if jpeg else f"{name}.png"
    if jpeg:
        image.convert("RGB").save(folder / filename, quality=88, optimize=True)
    else:
        image.save(folder / filename, optimize=True)
    (folder / "Contents.json").write_text(json.dumps({
        "images": [{"filename": filename, "idiom": "universal"}],
        "info": {"author": "xcode", "version": 1},
        "properties": {"template-rendering-intent": "original"},
    }, indent=2) + "\n")


def shrink(image: Image.Image, limit: int) -> Image.Image:
    image = image.convert("RGBA")
    side = max(image.size)
    if side <= limit:
        return image
    scale = limit / side
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    return image.resize(size, Image.Resampling.LANCZOS)


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    (OUT / "Contents.json").write_text(json.dumps({"info": {"author": "xcode", "version": 1}}, indent=2) + "\n")
    for path in sorted((ART / "pandas").glob("*.png")):
        imageset(f"Panda-{path.stem}", shrink(Image.open(path), PANDA_PX))
    for path in sorted((ART / "pandas-rim").glob("*.png")):
        imageset(f"PandaRim-{path.stem}", shrink(Image.open(path), PANDA_PX))
    for path in sorted((ART / "grounds").glob("*.png")):
        image = Image.open(path).convert("RGBA")
        ground = image.resize((image.width // GRID, image.height // GRID), Image.Resampling.NEAREST)
        imageset(f"Ground-{path.stem}", ground)
        # The outermost column on each side is soft and drew a line at every join; mirroring every other
        # tile makes each join meet its own reflection.
        tile = ground.crop((1, 0, ground.width - 1, ground.height))
        strip = Image.new("RGBA", (tile.width * STRIP_TILES, tile.height), (0, 0, 0, 0))
        for n in range(STRIP_TILES):
            strip.paste(tile if n % 2 == 0 else tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT), (n * tile.width, 0))
        imageset(f"GroundStrip-{path.stem}", strip)
    for path in sorted((ART / "sky-square").glob("*.png")):
        imageset(f"SkySquare-{path.stem}", shrink(Image.open(path), SKY_SQUARE_PX), jpeg=True)
    for path in sorted((ART / "sky-wide").glob("*.png")):
        imageset(f"SkyWide-{path.stem}", shrink(Image.open(path), SKY_WIDE_PX), jpeg=True)
    for path in sorted((ART / "floor-wide").glob("*.png")):
        imageset(f"Floor-{path.stem}", shrink(Image.open(path), FLOOR_PX))


if __name__ == "__main__":
    main()
