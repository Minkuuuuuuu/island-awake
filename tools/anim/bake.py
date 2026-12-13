#!/usr/bin/env python3
"""The pandas and the floating bits as timer-driven OpenType SVG fonts.

    python3 -I tools/anim/bake.py            # Pillow, numpy, scipy, fontTools
    python3 -I tools/anim/bake.py --check    # also draws check sheets into build/anim-check/ (needs cairosvg)

The way it works is not ours. Bryce Bostwick's WidgetAnimation (MIT,
https://github.com/brycebostwick/WidgetAnimation) found that a timer text drawn in a custom font, whose
two-digit seconds are ligatures, changes picture every second inside a widget or a Live Activity. Elle's
ios-app-where-it-breaks, chapter 06 (PolyForm Noncommercial,
https://github.com/Cheiineeey/ios-app-where-it-breaks/tree/main/06-animated-character), turned it into
colour SVG glyphs, layered timers and masks, and the Swift in Island/Animation/. This file uses three
helpers from her generator, tools/anim/framefont.py (unchanged), and follows its glyph placement: the
content is scaled to 430/500 of the em and its bottom sits 35/500 above the baseline. The Swift side works
back from that (Island/PandaGlyphs.swift for the pandas, Island/IslandMotion.swift for the bits) and every
place also takes the server's dx/dy/scale.

Writes Island/Animation/Fonts/*.ttf and Island/PandaGlyphs.swift (where each panda glyph sits on the
static picture it replaces).

Pandas: one 1 fps font per state and look (Panda1<State>, PandaRim1<State>), two glyphs, and the 60
two-digit second ligatures pointing at them in a slow rhythm: big moves rest 3 s and move 2 s
(s % 5 in 0, 1, 2 → first frame), small moves change every 2 s (s % 4 in 0, 1 → first frame). Faster
was tiring to look at. Before they go in:
- the frames go on a 4-px grid (they are smoothed pictures, not a clean grid of art pixels; a coarser
  grid loses thin lines like closed eyes): a cell is opaque when at least half of it is (alpha >= 128)
  and takes the colour most of its opaque pixels have, never an average;
- the fur becomes one white, one black and one outline black (flatten_fur): a picture from an image
  model has dozens of near-whites, and in a font every colour is its own path, with a hairline seam
  between neighbouring paths that shows the sky through like contour lines;
- everything else is cut to the fewest colours that keep it (median cut, then weighted k-means in Lab, so
  a small blush or raindrop keeps its own colour; plain median cut eats them);
- every rectangle is drawn a quarter cell larger on each side so neighbours overlap (svg_paths).
The rimmed look adds one art pixel of (244, 242, 236) around the panda, for black grounds.

Floating bits: one font per frame, a 2 s loop, 2f fonts; font i only ever shows frame i, so every
ligature of a font points at its one glyph. Positions are in pt of a 250-pt home widget.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables
from fontTools.ttLib.tables.S_V_G_ import SVGDocument
from fontTools.ttLib.tables._g_l_y_f import Glyph

sys.path.insert(0, str(Path(__file__).resolve().parent))
from framefont import DIGITS, _DESC, rename  # noqa: E402  (Elle's generator, unchanged; see the top)

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = Path(__file__).resolve().parent / "CatFont0-Regular.ttf"
ART = ROOT / "art"
FONTS = ROOT / "Island" / "Animation" / "Fonts"
GEOMETRY = ROOT / "Island" / "PandaGlyphs.swift"
CHECK = ROOT / "build" / "anim-check"

RIM = (244, 242, 236, 255)
BIG = ("upset", "missing", "morning", "cozy", "anniversary", "spring_festival", "christmas")
SMALL = ("happy", "night", "rain", "garden")
COARSE = ("happy", "upset", "missing")
PANDA_GRID = 4
# The fur is one white and one black, the outline one black (see flatten_fur).
FUR_WHITE = (255, 255, 255)     # the most common near-white in the frames
FUR_BLACK = (42, 42, 42)        # the most common near-black of the fur (the 4-level bin 40 has the most)
LINE_BLACK = (0, 0, 0)          # the outline
FUR_CHROMA_WHITE, FUR_LIGHT = 6.0, 86.0     # Lab: chroma below / lightness above → white fur
FUR_CHROMA_DARK, FUR_DARK = 9.0, 36.0       # chroma below, lightness 6 … 36 → black fur; below 6 → outline
FUR_MIN_CELLS = 20                          # a region must hold this much black fur to count as the panda
PANDA_COLOURS = (12, 16, 24, 32, 48, 64, 96, 128)   # for what is not fur
PANDA_FONT_BUDGET = 90 * 1024
COLOUR_ERROR = 6.0           # 95th percentile ΔE (CIE76) on coloured cells
EL_COLOURS = (8, 12, 16)      # an element gets the fewest that keep its colours (ΔE <= 4)


def title(name: str) -> str:
    return name[:1].upper() + name[1:]


# ---- SVG from an RGBA array -----------------------------------------------------------------------

def rects(rgba: np.ndarray) -> dict[tuple[int, int, int, int], list[list[int]]]:
    """Merge equal runs in a row, then equal runs straight below (as Elle's generator does), per colour."""
    height, width = rgba.shape[:2]
    out: dict[tuple[int, int, int, int], list[list[int]]] = {}
    above: dict[tuple, list[int]] = {}
    for y in range(height):
        row = {}
        x = 0
        line = rgba[y]
        while x < width:
            if line[x, 3] == 0:
                x += 1
                continue
            colour = tuple(int(v) for v in line[x])
            x0 = x
            while x < width and tuple(int(v) for v in line[x]) == colour:
                x += 1
            key = (colour, x0, x - x0)
            rect = above.get(key)
            if rect is not None and rect[1] + rect[3] == y:
                rect[3] += 1
            else:
                rect = [x0, y, x - x0, 1]
                out.setdefault(colour, []).append(rect)
            row[key] = rect
        above = row
    return out


BLEED = 1      # every rectangle reaches this far past its own edges, in quarters of a grid cell
QUARTERS = 4   # paths are written in quarter cells (whole numbers), the group's scale divides it back


def svg_paths(rgba: np.ndarray, bleed: int = BLEED) -> str:
    """One path per colour, the biggest area first, in quarter-cell whole numbers with relative moves
    between rectangles (short). Every rectangle is drawn `bleed` quarters larger on each side, so
    neighbours overlap a little: where two colours (or two rectangles of one colour) meet, the
    renderer's anti-aliased edges no longer leave a hairline of the sky showing through (on a phone this
    looked like contour lines in the white fur). The later, smaller-area colour covers the strip.
    A see-through colour is not bled (it would darken where it overlaps itself)."""
    groups = rects(rgba)
    order = sorted(groups.items(), key=lambda item: -sum(w * h for _, _, w, h in item[1]))
    q = QUARTERS
    parts = []
    for (red, green, blue, alpha), items in order:
        opacity = f' fill-opacity="{alpha / 255:.2f}"' if alpha < 255 else ""
        b = bleed if alpha == 255 else 0
        d, px, py = [], None, None
        for x, y, w, h in items:
            X, Y, Wd, Ht = x * q - b, y * q - b, w * q + 2 * b, h * q + 2 * b
            d.append(f"M{X} {Y}" if px is None else f"m{X - px} {Y - py}")
            d.append(f"h{Wd}v{Ht}h-{Wd}z")
            px, py = X, Y
        parts.append(f'<path fill="#{red:02x}{green:02x}{blue:02x}"{opacity} d="{"".join(d)}"/>')
    return "".join(parts)


def svg_doc(glyph_id: int, groups: list[tuple[float, float, float, np.ndarray]]) -> str:
    """groups: (translate x, translate y, scale, rgba) in em units below the baseline-relative origin."""
    body = "".join(f'<g transform="translate({tx:.2f} {ty:.2f}) scale({s / QUARTERS:.6f})">{svg_paths(a)}</g>'
                   for tx, ty, s, a in groups)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="500" height="500" id="glyph{glyph_id}">'
            f'<!--{_DESC}-->{body}</svg>')


# ---- fonts from the template ---------------------------------------------------------------------

def ligature_table(font: TTFont):
    return next(subtable for lookup in font["GSUB"].table.LookupList.Lookup
                for subtable in lookup.SubTable if hasattr(subtable, "ligatures"))


def font_with_glyphs(count: int) -> tuple[TTFont, list[str], dict[str, int]]:
    """The template with its 15 SVG glyphs dropped and `count` new empty glyphs for our frames."""
    font = TTFont(TEMPLATE)
    order = font.getGlyphOrder()
    new = [f"frame{index:03d}" for index in range(count)]
    combined = order + new
    font.setGlyphOrder(combined)
    glyf = font["glyf"]
    for glyph in new:
        glyf.glyphs[glyph] = Glyph()
        font["hmtx"].metrics[glyph] = (500, 0)
    glyf.glyphOrder = combined
    font["maxp"].numGlyphs = len(combined)
    if "post" in font:
        font["post"].extraNames = []
        font["post"].mapping = {}
    if "GDEF" in font:
        del font["GDEF"]
    if "DSIG" in font:
        del font["DSIG"]
    return font, new, {glyph: index for index, glyph in enumerate(combined)}


def set_ligatures(font: TTFont, glyph_for_second) -> None:
    table = ligature_table(font)
    table.ligatures = {}
    for second in range(60):
        item = otTables.Ligature()
        item.Component = [DIGITS[second % 10]]
        item.LigGlyph = glyph_for_second(second)
        item.CompCount = 2
        table.ligatures.setdefault(DIGITS[second // 10], []).append(item)


def save(font: TTFont, family: str) -> Path:
    rename(font, family)
    path = FONTS / f"{family}-Regular.ttf"
    font.save(path)
    return path


# ---- pandas --------------------------------------------------------------------------------------

def alpha_bbox(rgba: np.ndarray):
    ys, xs = np.nonzero(rgba[..., 3] >= 128)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def best_phase(rgba: np.ndarray, p: int) -> tuple[int, int]:
    """The grid offset whose cell centres best stand for the whole cell."""
    img = rgba.astype(np.int16)
    img[..., :3] *= (img[..., 3:4] >= 128)
    img[..., 3] = np.where(img[..., 3] >= 128, 255, 0)
    best = None
    for py in range(p):
        for px in range(p):
            h = (img.shape[0] - py) // p * p
            w = (img.shape[1] - px) // p * p
            block = img[py:py + h, px:px + w].reshape(h // p, p, w // p, p, 4)
            centre = block[:, p // 2, :, p // 2][:, None, :, None, :]
            miss = int((np.abs(block - centre).max(axis=4) > 24).sum())
            if best is None or miss < best[0]:
                best = (miss, px, py)
    return best[1], best[2]


def to_cells(rgba: np.ndarray, p: int, phase: tuple[int, int]) -> tuple[np.ndarray, tuple[int, int]]:
    """One colour per grid cell, from its opaque pixels only (alpha >= 128): opaque when at least half the
    cell is, in the colour most of those pixels have (5-bit bins; the cell takes the mean of the pixels in
    the winning bin, all of one colour to within 8 levels). Never an average across colours or with the
    transparent area. The grid starts one cell before the canvas so nothing at an edge is lost. Returns
    the cells and the canvas-px position of cell (0, 0)."""
    px, py = phase
    x0, y0 = px - p, py - p
    cols = (rgba.shape[1] - x0) // p + 1
    rows = (rgba.shape[0] - y0) // p + 1
    padded = np.zeros((rows * p, cols * p, 4), np.uint8)
    padded[-y0:-y0 + rgba.shape[0], -x0:-x0 + rgba.shape[1]] = rgba
    blocks = padded.reshape(rows, p, cols, p, 4).transpose(0, 2, 1, 3, 4).reshape(rows * cols, p * p, 4)
    solid = blocks[..., 3] >= 128
    rgb = blocks[..., :3].astype(np.int32)
    keys = np.where(solid, (rgb[..., 0] >> 3) * 1024 + (rgb[..., 1] >> 3) * 32 + (rgb[..., 2] >> 3), -1)
    order = np.sort(keys, axis=1)
    changed = np.ones_like(order, bool)
    changed[:, 1:] = order[:, 1:] != order[:, :-1]
    index = np.arange(order.shape[1])[None, :].repeat(order.shape[0], 0)
    start = np.maximum.accumulate(np.where(changed, index, 0), axis=1)
    run = np.where(order >= 0, index - start + 1, 0)
    mode = order[np.arange(order.shape[0]), run.argmax(axis=1)]
    pick = (keys == mode[:, None]) & solid
    count = pick.sum(axis=1)
    mean = (rgb * pick[..., None]).sum(axis=1) / np.maximum(count, 1)[:, None]
    opaque = solid.sum(axis=1) * 2 >= p * p
    out = np.zeros((rows * cols, 4), np.uint8)
    out[opaque, :3] = mean[opaque].round().astype(np.uint8)
    out[opaque, 3] = 255
    return out.reshape(rows, cols, 4), (x0, y0)


def lab(rgb: np.ndarray) -> np.ndarray:
    """sRGB 0–255 → CIE Lab (D65)."""
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]).T
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def colour_error(before: list[np.ndarray], after: list[np.ndarray]) -> float:
    """95th-percentile ΔE on the coloured cells (chroma > 15), where a shift in hue shows."""
    o = np.concatenate([lab(a[a[..., 3] > 0][:, :3]) for a in before])
    q = np.concatenate([lab(b[a[..., 3] > 0][:, :3]) for a, b in zip(before, after)])
    coloured = np.hypot(o[:, 1], o[:, 2]) > 15
    if not coloured.any():
        return 0.0
    return float(np.percentile(np.linalg.norm(o - q, axis=1)[coloured], 95))


def median_cut(pixels: np.ndarray, colours: int) -> np.ndarray:
    """Classic median cut: keep splitting the box whose widest channel spans the most, at its median,
    then take each box's mean. (Pillow's MEDIANCUT splits by population and spends the palette on
    near-whites and near-blacks, losing a small pink mouth or blue drop.)"""
    boxes = [pixels]
    while len(boxes) < colours:
        spans = [(b.max(axis=0) - b.min(axis=0)).max() if len(b) > 1 else -1 for b in boxes]
        k = int(np.argmax(spans))
        if spans[k] <= 0:
            break
        box = boxes.pop(k)
        channel = int((box.max(axis=0) - box.min(axis=0)).argmax())
        box = box[box[:, channel].argsort(kind="stable")]
        middle = len(box) // 2
        boxes += [box[:middle], box[middle:]]
    return np.array([b.mean(axis=0).round() for b in boxes], np.int32)


def quantise(arrays: list[np.ndarray], colours: int) -> list[np.ndarray]:
    """At most `colours` colours over the arrays together, from their opaque cells only: median cut to
    start, then k-means in Lab over the distinct colours weighted by the square root of how often each
    appears (so a small blush is not out-voted by the white fur); every opaque cell then takes its nearest
    palette colour in Lab. No dithering."""
    opaque = np.concatenate([a[a[..., 3] > 0][:, :3] for a in arrays])
    unique, counts = np.unique(opaque, axis=0, return_counts=True)
    if len(unique) <= colours:
        return arrays
    points, weight = lab(unique), np.sqrt(counts)
    centres = lab(median_cut(opaque.astype(np.int32), colours))
    for _ in range(25):
        member = ((points[:, None, :] - centres[None]) ** 2).sum(axis=2).argmin(axis=1)
        for j in range(len(centres)):
            m = member == j
            if m.any():
                centres[j] = (points[m] * weight[m, None]).sum(axis=0) / weight[m].sum()
    palette = []
    for j in range(len(centres)):
        m = member == j
        if m.any():
            palette.append(((unique[m] * weight[m, None]).sum(axis=0) / weight[m].sum()).round())
    palette = np.array(palette, np.int32)
    palette_lab = lab(palette)
    out = []
    for a in arrays:
        b = a.copy()
        mask = b[..., 3] > 0
        if mask.any():
            nearest = ((lab(b[mask][:, :3])[:, None, :] - palette_lab[None]) ** 2).sum(axis=2).argmin(axis=1)
            b[mask, :3] = palette[nearest].astype(np.uint8)
        out.append(b)
    return out


def fewest_colours(arrays: list[np.ndarray], choices, limit: float, fits=lambda q: True):
    """The fewest colours from `choices` whose error is within `limit` (and that `fits`); otherwise the
    most that still fit."""
    best = None
    for colours in choices:
        q = quantise(arrays, colours)
        if not fits(q):
            break
        best = (colours, q, colour_error(arrays, q))
        if best[2] <= limit:
            break
    if best is None:
        q = quantise(arrays, choices[0])
        best = (choices[0], q, colour_error(arrays, q))
    return best


def flatten_fur(cells: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The panda's white fur → FUR_WHITE, black fur → FUR_BLACK, outline → LINE_BLACK. Only in connected
    regions (8-neighbour) of white, black and outline cells that hold at least FUR_MIN_CELLS of black
    fur: the panda itself, and what touches it the same way (the Christmas hat's white trim). Detached
    pale things (the coffee's steam, the cup, the bouquet's wrap, the Christmas pompom) and anything with
    colour (blush, tongue, paw pads, hats, gifts, scarves, lamp, moon, leaves, raindrops …) are left as
    they are. A neutral grey (chroma < 4) right against the panda goes to the nearest of the three; a
    tinted grey (the hat's blue-grey line) stays. Returns the cells and the mask of what was set."""
    from scipy import ndimage

    out = cells.copy()
    lab_cells = lab(cells[..., :3])
    light, chroma = lab_cells[..., 0], np.hypot(lab_cells[..., 1], lab_cells[..., 2])
    solid = cells[..., 3] > 0
    white = solid & (chroma < FUR_CHROMA_WHITE) & (light > FUR_LIGHT)
    line = solid & (chroma < FUR_CHROMA_DARK) & (light < 6)
    fur = solid & (chroma < FUR_CHROMA_DARK) & (light >= 6) & (light < FUR_DARK)
    labels, count = ndimage.label(white | fur | line, structure=np.ones((3, 3)))
    panda_ids = [i for i in range(1, count + 1) if (fur & (labels == i)).sum() >= FUR_MIN_CELLS]
    panda = np.isin(labels, panda_ids)
    near = ndimage.binary_dilation(panda, structure=np.ones((3, 3))) & solid & ~panda & (chroma < 4)
    targets = np.array([FUR_WHITE, FUR_BLACK, LINE_BLACK])
    nearest = np.abs(light[..., None] - lab(targets)[None, None, :, 0]).argmin(axis=2)
    done = np.zeros(cells.shape[:2], bool)
    for mask, colour in ((panda & white, FUR_WHITE), (panda & fur, FUR_BLACK), (panda & line, LINE_BLACK)):
        out[mask, :3] = colour
        done |= mask
    for k, colour in enumerate((FUR_WHITE, FUR_BLACK, LINE_BLACK)):
        mask = near & (nearest == k)
        out[mask, :3] = colour
        done |= mask
    return out, done


def dilate(cells: np.ndarray, radius: int) -> np.ndarray:
    """`radius` cells of rim around the panda (square), the panda itself on top."""
    a = cells[..., 3] > 0
    padded = np.pad(a, radius)
    grown = np.zeros_like(a)
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            grown |= padded[radius + dy:radius + dy + a.shape[0], radius + dx:radius + dx + a.shape[1]]
    out = cells.copy()
    ring = grown & ~a
    out[ring] = RIM
    return out


def cells_bbox(cells: np.ndarray, origin, p):
    ys, xs = np.nonzero(cells[..., 3] > 0)
    return (origin[0] + int(xs.min()) * p, origin[1] + int(ys.min()) * p,
            origin[0] + (int(xs.max()) + 1) * p, origin[1] + (int(ys.max()) + 1) * p)


def panda_frames(state: str):
    if state == "happy":
        # happy has no second frame: the same picture one art pixel (12 px) higher is the second
        a = np.array(Image.open(ART / "pandas" / "happy.png").convert("RGBA"))
        canvas = np.zeros((a.shape[0] + 12, a.shape[1], 4), np.uint8)
        A, B = canvas.copy(), canvas.copy()
        A[12:] = a
        B[:a.shape[0]] = a
        return A, B
    A = np.array(Image.open(ART / "frames" / f"{state}_a.png").convert("RGBA"))
    B = np.array(Image.open(ART / "frames" / f"{state}_b.png").convert("RGBA"))
    return A, B


def render_cells(cells: np.ndarray, p: int) -> Image.Image:
    return Image.fromarray(cells, "RGBA").resize((cells.shape[1] * p, cells.shape[0] * p), Image.NEAREST)


def bake_panda(state: str, sheet_rows: list) -> dict:
    p = PANDA_GRID
    A, B = panda_frames(state)
    phase_a, phase_b = best_phase(A, p), best_phase(B, p)
    raw_a, origin_a = to_cells(A, p, phase_a)
    raw_b, origin_b = to_cells(B, p, phase_b)
    ring = max(1, round((12 if state in COARSE else 6) / p))

    def fits(q):
        # the rimmed font is the bigger one: both frames with their rim, plus the font's own ~6 KB
        rimmed = [dilate(np.pad(c, ((ring, ring), (ring, ring), (0, 0))), ring) for c in q]
        return sum(len(svg_paths(c)) for c in rimmed) + 6 * 1024 <= PANDA_FONT_BUDGET

    # The fur first, then the colours of everything else (the fur stays out of the palette).
    (flat_a, done_a), (flat_b, done_b) = flatten_fur(raw_a), flatten_fur(raw_b)
    rest_a, rest_b = flat_a.copy(), flat_b.copy()
    rest_a[done_a, 3] = 0
    rest_b[done_b, 3] = 0

    def put_back(q):
        a, b = q[0].copy(), q[1].copy()
        a[done_a] = flat_a[done_a]
        b[done_b] = flat_b[done_b]
        return [a, b]

    colours, rest, error = fewest_colours([rest_a, rest_b], PANDA_COLOURS, COLOUR_ERROR, lambda q: fits(put_back(q)))
    cells_a, cells_b = put_back(rest)
    sheet_rows.append((state, A, cells_a, origin_a, p, colours, error))
    geometry = {"colours": colours, "error": round(error, 1)}
    for rim in (False, True):
        ca, cb = (np.pad(c, ((ring, ring), (ring, ring), (0, 0))) for c in (cells_a, cells_b))
        oa, ob = (origin_a[0] - ring * p, origin_a[1] - ring * p), (origin_b[0] - ring * p, origin_b[1] - ring * p)
        if rim:
            ca, cb = dilate(ca, ring), dilate(cb, ring)
        box_a, box_b = cells_bbox(ca, oa, p), cells_bbox(cb, ob, p)
        ux0, uy0 = min(box_a[0], box_b[0]), min(box_a[1], box_b[1])
        ux1, uy1 = max(box_a[2], box_b[2]), max(box_a[3], box_b[3])
        uw, uh = ux1 - ux0, uy1 - uy0
        s = 430 / max(uw, uh)                       # em units per canvas px
        ox = (500 - uw * s) / 2 - ux0 * s
        oy = (500 - uh * s) - uy0 * s - 35 - 500     # canvas px → em, baseline-relative

        font, glyphs, ids = font_with_glyphs(2)
        docs = []
        for glyph, cells, origin in ((glyphs[0], ca, oa), (glyphs[1], cb, ob)):
            gid = ids[glyph]
            docs.append(SVGDocument(svg_doc(gid, [(ox + origin[0] * s, oy + origin[1] * s, s * p, cells)]),
                                    gid, gid, False))
        font["SVG "].docList = docs
        cycle, rest = (5, 3) if state in BIG else (4, 2)
        set_ligatures(font, lambda second: glyphs[0] if second % cycle < rest else glyphs[1])
        family = f"{'PandaRim' if rim else 'Panda'}1{title(state)}"
        path = save(font, family)

        # Where the glyph box sits on the static picture it replaces (fractions of that square canvas).
        static = np.array(Image.open(ART / ("pandas-rim" if rim else "pandas") / f"{state}.png").convert("RGBA"))
        side = static.shape[0]
        sx0, sy0, sx1, sy1 = alpha_bbox(static)
        tx, ty = sx0 - box_a[0], sy1 - box_a[3]     # frame-A canvas px → static canvas px (left, feet)
        glyph_left = ux0 - (500 - uw * s) / 2 / s + tx
        glyph_top = uy1 - 465 / s + ty
        geometry["rim" if rim else "plain"] = {
            "box": [glyph_left / side, glyph_top / side, 500 / s / side],
            "panda": [sx0 / side, sy0 / side, sx1 / side, sy1 / side],
            "bytes": path.stat().st_size,
            "em_per_px": s,
            "panda_px": (box_a[3] - box_a[1]) - (2 * ring * p if rim else 0),
            "error_px": [abs((box_a[2] - box_a[0]) - (sx1 - sx0)), abs((box_a[3] - box_a[1]) - (sy1 - sy0))],
        }
    return geometry


# ---- floating bits ---------------------------------------------------------------------------------

S = 2            # canvas px per pt: 2 = the 0.5-pt grid; set per font set by use_grid()
W = 250 * S
_ELEMENTS: dict[str, Image.Image] = {}

# Budgets (bytes) per font set. Each element keeps the colours it needs (8 / 12 / 16, ΔE <= 4); a set
# that does not fit is first held to 12, then 8 colours an element on the 0.5-pt grid (the hues stay:
# the palette is k-means over the opaque pixels, fewer colours only means fewer shading steps, which
# mostly vanish when a 100-px drawing becomes 10–40 px), and only then goes on the 1-pt grid. What each
# set got is written to check/font-sizes.json.
BUDGET = {"widget": 500 * 1024, "lock": 250 * 1024, "island": 80 * 1024, "hearts": 80 * 1024}
TRIES = ((2, None), (2, 12), (2, 8), (1, None), (1, 8), (1, 6))
EL_LIMIT: int | None = None
EL_CHOSEN: dict[str, tuple[int, float]] = {}


def use_grid(px_per_pt: int, colours: int | None) -> None:
    global S, W, LOCK_W, LOCK_H, ISLAND, HEART, EL_LIMIT
    S, W = px_per_pt, 250 * px_per_pt
    LOCK_W, LOCK_H = 540 * px_per_pt, 158 * px_per_pt
    ISLAND, HEART = 120 * px_per_pt, 60 * px_per_pt
    EL_LIMIT = colours
    _ELEMENTS.clear()


def element_raw(name: str) -> np.ndarray:
    """A cut element with its soft halo gone: alpha >= 128 stays (opaque), the rest, colour and all, goes
    (the transparent area of these PNGs carries grey noise in its RGB)."""
    a = np.array(Image.open(ART / "elements" / f"{name}.png").convert("RGBA"))
    keep = a[..., 3] >= 128
    a[keep, 3] = 255
    a[~keep] = 0
    return a


def element(name: str) -> Image.Image:
    """element_raw with its colours cut to the fewest that keep them (opaque pixels only)."""
    if name not in _ELEMENTS:
        a = element_raw(name)
        choices = tuple(c for c in EL_COLOURS if EL_LIMIT is None or c <= EL_LIMIT) or (EL_LIMIT,)
        colours, (q,), error = fewest_colours([a], choices, 4.0)
        EL_CHOSEN[name] = (colours, round(error, 1))
        _ELEMENTS[name] = Image.fromarray(q, "RGBA")
    return _ELEMENTS[name]


def el(name, pt=None, h=None):
    im = element(name)
    if pt:
        return im.resize((max(1, round(pt * S)), max(1, round(pt * S * im.height / im.width))), Image.NEAREST)
    return im.resize((max(1, round(h * S * im.width / im.height)), max(1, round(h * S))), Image.NEAREST)


def level(k: float) -> float:
    """Fades in four steps (and nothing under the first half step)."""
    k = max(0.0, min(1.0, k))
    return 0.0 if k < 0.125 else min(1.0, round(k * 4) / 4)


def fade(im, k):
    im = im.copy()
    v = level(k)
    im.putalpha(im.split()[3].point(lambda a: int(round(a * v))))
    return im


def fall(layer, u, cols, speed=1, slant=0, up=False, flip=False, H=290):
    """Columns of falling pieces: every piece advances `speed` spacings per loop, so the loop closes."""
    for x, sprite, n, phase, sway in cols:
        gap = H / n
        for j in range(n + 1):
            prog = ((j + speed * u + phase) * gap) % (H + gap)
            y = (H - prog - 40) if up else (prog - 40)
            wob = math.sin(2 * math.pi * (u + phase + j * 0.37))
            sp = sprite.transpose(Image.FLIP_LEFT_RIGHT) if (flip and wob < 0) else sprite
            layer.alpha_composite(sp, (max(-sp.width, min(layer.width, round((x + sway * wob + slant * prog / H) * S - sp.width / 2))),
                                       round(y * S)))


def grass(layer, u, y_bottom_px):
    for i, (sprite, x, h) in enumerate((("grass_a", 14, 20), ("grass_c", 52, 17), ("grass_b", 92, 19))):
        g = np.array(el(sprite, h=h))
        k = round(math.sin(2 * math.pi * (u + i * .31)) * 1.4) * round(1.2 * S)
        top = g.shape[0] * 55 // 100
        out = g.copy()
        out[:top] = np.roll(g[:top], k, axis=1)
        mid = g.shape[0] * 78 // 100
        out[top:mid] = np.roll(g[top:mid], k // 2, axis=1)
        layer.alpha_composite(Image.fromarray(out), (x * S, y_bottom_px - round((h + 7) * S)))


def falling(kind: str, u: float) -> Image.Image:
    """One 250-pt square of a kind's moving things (no grass)."""
    L = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    if kind == "snow":
        fall(L, u, [(26, el("snow_b", 15), 3, .10, 5), (66, el("snow_c", 9), 4, .55, 4), (104, el("snow_a", 19), 2, .35, 6),
                    (140, el("snow_c", 8), 4, .80, 3), (176, el("snow_b", 13), 3, .65, 5), (214, el("snow_c", 10), 4, .20, 4),
                    (238, el("snow_b", 12), 3, .90, 3)])
    elif kind == "petals":
        fall(L, u, [(10, el("petal_a", 11), 2, .15, 6), (58, el("petal_white", 9), 3, .60, 5), (104, el("petal_b", 9), 2, .40, 7),
                    (150, el("petal_c", 8), 3, .85, 5), (196, el("petal_a", 9), 2, .05, 6)], slant=34, flip=True)
    elif kind == "leaves":
        fall(L, u, [(40, el("ginkgo_c", 12), 2, .10, 8), (92, el("maple_b", 12), 2, .55, 9), (146, el("ginkgo_b", 13), 2, .30, 8),
                    (204, el("maple_c", 12), 2, .75, 9), (250, el("ginkgo_c", 10), 2, .45, 7)], slant=-30, flip=True)
    elif kind == "seeds":
        fall(L, u, [(20, el("seed_b", 11), 2, .20, 6), (84, el("seed_a", 12), 2, .65, 7), (150, el("seed_b", 9), 2, .40, 6),
                    (210, el("seed_a", 10), 2, .90, 5)], slant=30, up=True)
    elif kind == "rain":
        streaks = [el(n, h=hh) for n, hh in (("rain_d", 17), ("rain_e", 13), ("rain_c", 9), ("rain_f", 12), ("rain_a", 10), ("rain_b", 11))]
        fall(L, u, [(30 + 36 * i, streaks[i % 6], 3, (i * .37) % 1, 0) for i in range(8)], speed=3, slant=-36)
    elif kind == "stars":
        for i, (x, y, sp, pt) in enumerate(((36, 150, "sparkle_a", 12), (92, 122, "sparkle_b", 8), (150, 150, "sparkle_c", 6),
                                             (200, 96, "sparkle_b", 7), (62, 196, "sparkle_c", 5))):
            L.alpha_composite(fade(el(sp, pt), .25 + .75 * abs(math.sin(math.pi * (u + i * .23)))), (x * S, y * S))
        for i, (x, y, sp) in enumerate(((54, 178, "firefly_a"), (112, 160, "firefly_b"))):
            a = 2 * math.pi * (u + i * .5)
            L.alpha_composite(fade(el(sp, 17), .65 + .35 * math.sin(2 * a)),
                              (round((x + 9 * math.cos(a)) * S), round((y + 5 * math.sin(a)) * S)))
    elif kind == "fireworks":
        fw = element("firework")
        base_w = 84 * S
        for i, (x, y, k) in enumerate(((20, 96, 1.0), (150, 84, .7))):
            v = (u + i * .5) % 1
            s = .55 + .45 * min(1, v * 2.2)
            gw = max(1, round(base_w * s * k))
            g = fw.resize((gw, max(1, round(gw * fw.height / fw.width))), Image.NEAREST)
            if i:
                g = g.transpose(Image.FLIP_LEFT_RIGHT)
            full_h = base_w * k * fw.height / fw.width
            L.alpha_composite(fade(g, 1.0 if v < .55 else (1 - v) / .45),
                              (round(x * S + (base_w * k - g.width) / 2), round(y * S + (full_h - g.height) / 2)))
        fall(L, u, [(24, el("confetti_a", 7), 2, .2, 5), (80, el("confetti_b", 6), 2, .7, 6), (128, el("confetti_c", 6), 2, .45, 5)], flip=True)
    return L


KINDS = ("snow", "petals", "seeds", "leaves", "rain", "stars", "fireworks")
WITH_GRASS = ("petals", "seeds")


def widget_frame(kind: str, u: float) -> Image.Image:
    L = falling(kind, u)
    if kind == "rain":
        L.alpha_composite(fade(el("puddle", 44), .75 + .25 * math.sin(2 * math.pi * u)), (round(34 * S), W - round(30 * S)))
    if kind in WITH_GRASS:
        grass(L, u, W)
    return L


LOCK_W, LOCK_H = 540 * S, 158 * S


def lock_frame(kind: str, u: float) -> Image.Image:
    """The card's band (540 × 158): the square's bits three times along it, bottoms on the band's bottom."""
    L = Image.new("RGBA", (LOCK_W, LOCK_H), (0, 0, 0, 0))
    square = falling(kind, u)
    if kind == "rain":
        square.alpha_composite(fade(el("puddle", 44), .75 + .25 * math.sin(2 * math.pi * u)), (round(34 * S), W - round(30 * S)))
    for i in range(3):
        L.alpha_composite(square, (i * W, LOCK_H - W))
    if kind in WITH_GRASS:
        grass(L, u, LOCK_H)
    return L


ISLAND = 120 * S


def island_frame(kind: str, u: float) -> Image.Image:
    """A 120-pt square around the panda on the open island: two or three things only."""
    L = Image.new("RGBA", (ISLAND, ISLAND), (0, 0, 0, 0))
    if kind == "snow":
        fall(L, u, [(10, el("snow_c", 7), 2, .1, 2), (98, el("snow_b", 9), 2, .6, 2), (80, el("snow_c", 6), 2, .35, 2)], H=160)
    elif kind == "rain":
        fall(L, u, [(14, el("rain_d", h=12), 2, .1, 0), (96, el("rain_e", h=10), 2, .55, 0), (110, el("rain_c", h=8), 2, .3, 0)],
             speed=3, slant=-16, H=160)
    return L


HEART = 60 * S
HEART_X0, HEART_Y0 = -37, -14     # the hearts' square, from the panda's top-left corner (pt)


def hearts_frame(u: float) -> Image.Image:
    """Three small hearts rising, drawn in a 60-pt square whose top-left is (-37, -14) from the panda's top-left."""
    L = Image.new("RGBA", (HEART, HEART), (0, 0, 0, 0))
    for i, (sp, pt, ox) in enumerate((("heart_s_b", 11, -6), ("heart_s_c", 9, 14), ("heart_s_a", 10, 30))):
        v = (u + i / 3) % 1
        x = -4 + ox + 3 * math.sin(2 * math.pi * v) - 20 - HEART_X0
        y = 34 - 46 * v - HEART_Y0
        L.alpha_composite(fade(el(sp, pt), 1 - v ** 2), (round(x * S), round(y * S)))
    return L


def bake_fitting(prefix: str, fps: int, frame, canvas_pt: tuple[int, int], budget: int):
    """bake_layers at the finest grid / most colours that fit the budget."""
    for px_per_pt, colours in TRIES:
        use_grid(px_per_pt, colours)
        paths = bake_layers(prefix, fps, frame, (canvas_pt[0] * S, canvas_pt[1] * S))
        total = sum(p.stat().st_size for p in paths)
        if total <= budget:
            label = f"{1 / px_per_pt:g} pt grid, " + ("colours as needed" if colours is None else f"elements <= {colours} colours")
            return total, label, (px_per_pt, colours)
    raise SystemExit(f"{prefix}: {total} bytes, over {budget} even at a 1-pt grid with 6 colours")


def bake_layers(prefix: str, fps: int, frame, canvas: tuple[int, int]) -> list[Path]:
    """2 fps loop fonts: font i holds frame i only. `canvas` (w, h) in px is scaled to 430 em units wide
    (or tall, whichever is larger) and stands on the 35-unit bottom margin, centred across."""
    paths = []
    count = 2 * fps
    cw, ch = canvas
    s = 430 / max(cw, ch)
    tx, ty = (500 - cw * s) / 2, -35 - ch * s
    for i in range(count):
        image = np.array(frame(i / count))
        font, glyphs, ids = font_with_glyphs(1)
        gid = ids[glyphs[0]]
        font["SVG "].docList = [SVGDocument(svg_doc(gid, [(tx, ty, s, image)]), gid, gid, False)]
        set_ligatures(font, lambda second: glyphs[0])
        paths.append(save(font, f"{prefix}{i}"))
    return paths


# ---- the floating bits' check sheet -----------------------------------------------------------------

KIND_ELEMENTS = {
    "snow": ("snow_a", "snow_b", "snow_c"),
    "petals": ("petal_a", "petal_b", "petal_c", "petal_white", "grass_a", "grass_b", "grass_c"),
    "seeds": ("seed_a", "seed_b", "grass_a", "grass_b", "grass_c"),
    "leaves": ("ginkgo_b", "ginkgo_c", "maple_b", "maple_c"),
    "rain": ("rain_a", "rain_b", "rain_c", "rain_d", "rain_e", "rain_f", "puddle"),
    "stars": ("sparkle_a", "sparkle_b", "sparkle_c", "firefly_a", "firefly_b"),
    "fireworks": ("firework", "confetti_a", "confetti_b", "confetti_c"),
    "hearts": ("heart_s_a", "heart_s_b", "heart_s_c"),
}
KIND_SCENE = {"snow": "snow", "petals": "spring", "seeds": "summer", "leaves": "autumn", "rain": "summer",
              "stars": "night", "fireworks": "spring_festival", "hearts": "spring"}
CHECK_SIDE = 750      # 3x the 250-pt widget


def ground_square(scene: str, side: int) -> Image.Image:
    """The sky and floor for a scene as the home widget draws them (Island/IslandWidget.swift)."""
    sky = Image.open(ART / "sky-square" / f"{scene}.png").convert("RGBA")
    q = max(side / sky.width, side / sky.height)
    sky = sky.resize((round(sky.width * q), round(sky.height * q)), Image.LANCZOS)
    x0, y0 = round((sky.width - side) * .18), (sky.height - side) // 2
    out = sky.crop((x0, y0, x0 + side, y0 + side))
    season = {"snow": "winter"}.get(scene, scene)
    if season in ("spring", "summer", "autumn", "winter"):
        f = Image.open(ART / "grounds" / f"{season}.png").convert("RGBA")
        f = f.resize((side, round(f.height * side / f.width)), Image.NEAREST)
        out.alpha_composite(f, (0, side - f.height))
    else:
        f = Image.open(ART / "floor-wide" / f"{scene}.png").convert("RGBA")
        fw = round(side * (2.45 if scene == "night" else 2.05))
        f = f.resize((fw, round(f.height * fw / f.width)), Image.NEAREST)
        out.alpha_composite(f, (0, side - f.height))
    if scene == "snow":
        f = Image.open(ART / "floor-wide" / "snow.png").convert("RGBA")
        fw = round(side * 2.45)
        out.alpha_composite(f.resize((fw, round(f.height * fw / f.width)), Image.NEAREST), (0, 0))
    return out


def ground_band(scene: str, width: int, height: int) -> Image.Image:
    """The lock card's sky and floor (the mirrored strip for the seasons)."""
    sky = Image.open(ART / "sky-wide" / f"{scene}.png").convert("RGBA")
    q = max(width / sky.width, height / sky.height)
    sky = sky.resize((round(sky.width * q), round(sky.height * q)), Image.LANCZOS)
    x0, y0 = round((sky.width - width) * .18), (sky.height - height) // 2
    out = sky.crop((x0, y0, x0 + width, y0 + height))
    season = {"snow": "winter"}.get(scene, scene)
    tile = Image.open(ART / "grounds" / f"{season}.png").convert("RGBA")
    side = round(height * 250 / 158)
    tile = tile.resize((side, side), Image.NEAREST)
    tile = tile.crop((max(1, side // 241), 0, side - max(1, side // 241), side))
    for n in range(width // tile.width + 1):
        out.alpha_composite(tile if n % 2 == 0 else tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
                            (n * tile.width, height - side))
    return out


def on_ground(frame: Image.Image, ground: Image.Image) -> Image.Image:
    out = ground.copy()
    out.alpha_composite(frame.resize(ground.size, Image.NEAREST))
    return out


def element_pair(name: str, height: int) -> Image.Image:
    """An element as drawn (halo and all, on white) and as it goes into the font."""
    drawn = Image.open(ART / "elements" / f"{name}.png").convert("RGBA")
    baked = element(name)
    k = height / drawn.height
    size = (max(1, round(drawn.width * k)), height)
    tile = Image.new("RGBA", (size[0] * 2 + 12, height), (255, 255, 255, 255))
    tile.alpha_composite(drawn.resize(size, Image.LANCZOS), (0, 0))
    tile.alpha_composite(baked.resize(size, Image.NEAREST), (size[0] + 12, 0))
    return tile


# ---- check sheets drawn from the SVG glyphs inside the saved fonts ------------------------------------

def glyph_svgs(path: Path) -> list[str]:
    """The SVG documents of a saved font, in glyph order."""
    font = TTFont(path)
    return [doc.data for doc in sorted(font["SVG "].docList, key=lambda d: d.startGlyphID)]


def render_glyph(svg: str, px: int) -> Image.Image:
    """One glyph's em square (x 0…500, y -500…0 above the baseline) drawn at `px` × `px` by cairo."""
    import io
    import cairosvg

    inner = svg[svg.index(">") + 1:svg.rindex("</svg>")]
    wrapped = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{px}" height="{px}" viewBox="0 -500 500 500">'
               f"{inner}</svg>")
    png = cairosvg.svg2png(bytestring=wrapped.encode(), output_width=px, output_height=px)
    return Image.open(io.BytesIO(png)).convert("RGBA")


def canvas_from_glyph(svg: str, canvas: tuple[float, float], width_px: int) -> Image.Image:
    """Render a floating-bits glyph so its canvas (w × h, scaled to 430 em units across the larger side,
    centred across, bottom 35 units above the baseline) comes out `width_px` wide."""
    cw, ch = canvas
    units_per = 430 / max(cw, ch)
    em_px = width_px / (cw * units_per) * 500
    full = render_glyph(svg, round(em_px))
    k = full.width / 500
    left = (500 - cw * units_per) / 2 * k
    bottom = full.height - 35 * k
    height = ch * units_per * k
    return full.crop((round(left), round(bottom - height), round(left) + width_px, round(bottom)))


def fx_check(settings: dict) -> None:
    rows = []
    for kind in KINDS + ("hearts",):
        grid, limit = settings["hearts" if kind == "hearts" else f"widget {kind}"]
        use_grid(grid, limit)
        pairs = [element_pair(name, 72) for name in KIND_ELEMENTS[kind]]
        ground = ground_square(KIND_SCENE[kind], CHECK_SIDE)
        shots = []
        if kind == "hearts":
            for i in (0, 4):
                svg = glyph_svgs(FONTS / f"Fx4Hearts{i}-Regular.ttf")[0]
                shot = ground.copy()
                # missing's panda on the widget: frame at (108, 110), 128 pt; its drawn top-left ≈ (129, 117)
                shot.alpha_composite(canvas_from_glyph(svg, (60, 60), 180), ((129 - 37) * 3, (117 - 14) * 3))
                shots.append(shot)
        else:
            for i in (0, 8):
                svg = glyph_svgs(FONTS / f"Fx8{title(kind)}{i}-Regular.ttf")[0]
                shot = ground.copy()
                shot.alpha_composite(canvas_from_glyph(svg, (250, 250), CHECK_SIDE))
                shots.append(shot)
        label = (f"{kind} — widget set: {1 / grid:g}-pt grid; elements: "
                 + ", ".join(f"{n} {EL_CHOSEN[n][0]}c" for n in KIND_ELEMENTS[kind]))
        rows.append((label, pairs, shots))
    # one lock-card band and one open-island square
    grid, limit = settings["lock petals"]
    use_grid(grid, limit)
    band = ground_band("spring", 540 * 3, 158 * 3)
    band.alpha_composite(canvas_from_glyph(glyph_svgs(FONTS / "FxLock4Petals0-Regular.ttf")[0], (540, 158), 540 * 3))
    island = Image.new("RGBA", (120 * 3, 120 * 3), (0, 0, 0, 255))
    island.alpha_composite(canvas_from_glyph(glyph_svgs(FONTS / "FxIsland4Snow0-Regular.ttf")[0], (120, 120), 360))

    left = 420
    width = left + 2 * CHECK_SIDE + 60
    height = sum(CHECK_SIDE + 50 for _ in rows) + band.height + 60
    sheet = Image.new("RGBA", (max(width, band.width + island.width + 60), height), (226, 230, 224, 255))
    draw = ImageDraw.Draw(sheet)
    y = 10
    for label, pairs, shots in rows:
        draw.text((10, y), label + "  |  left: drawn / baked   right: the SVG glyphs of frame 0 and 8 (hearts 0 and 4) at 3x, by cairo",
                  fill=(40, 50, 45, 255))
        yy, xx = y + 24, 10
        for tile in pairs:
            if xx + tile.width > left:
                xx, yy = 10, yy + 82
            sheet.alpha_composite(tile, (xx, yy))
            xx += tile.width + 14
        for n, shot in enumerate(shots):
            sheet.alpha_composite(shot, (left + n * (CHECK_SIDE + 20), y + 24))
        y += CHECK_SIDE + 50
    draw.text((10, y), "lock card (FxLock4Petals0, spring, 3x)  |  open island (FxIsland4Snow0, 3x) — SVG glyphs", fill=(40, 50, 45, 255))
    sheet.alpha_composite(band, (10, y + 24))
    sheet.alpha_composite(island, (band.width + 40, y + 24))
    sheet.convert("RGB").save(CHECK / "fx-check.png", optimize=True)


DEEP_BLUE = (0x1F, 0x4A, 0x63, 255)
PALE = (226, 230, 224, 255)


def panda_glyph(state: str, rim: bool, frame: int, geometry: dict, panda_height: int = 384) -> Image.Image:
    """A panda glyph from its saved font, drawn so the first frame's panda is `panda_height` px tall,
    cropped to what it draws."""
    look = geometry[state]["rim" if rim else "plain"]
    svg = glyph_svgs(FONTS / f"{'PandaRim' if rim else 'Panda'}1{title(state)}-Regular.ttf")[frame]
    em_px = round(panda_height * 500 / (look["panda_px"] * look["em_per_px"]))
    image = render_glyph(svg, em_px)
    return image.crop(image.getbbox())


def panda_svg_checks(geometry: dict) -> None:
    """The drawing next to frame A and B as baked (cairo draws the SVG in the font), at 3x the widget
    (128 pt → 384 px), on the deep blue of a night sky (where seams show) and on a pale ground."""
    for ground, name, looks in ((DEEP_BLUE, "panda-svg-check.png", (False, True)),
                                (PALE, "panda-svg-check-light.png", (False,))):
        rows = []
        for state in BIG + SMALL:
            A, _ = panda_frames(state)
            drawn = Image.fromarray(A, "RGBA")
            drawn = drawn.crop(drawn.getchannel("A").point(lambda v: 255 if v >= 128 else 0).getbbox())
            k = 384 / drawn.height
            cells = [drawn.resize((round(drawn.width * k), 384), Image.LANCZOS)]
            for rim in looks:
                cells += [panda_glyph(state, rim, 0, geometry), panda_glyph(state, rim, 1, geometry)]
            rows.append((state, cells))
        width = max(sum(c.width for c in cells) + 30 * len(cells) for _, cells in rows) + 20
        height = sum(max(c.height for c in cells) + 40 for _, cells in rows) + 20
        sheet = Image.new("RGBA", (width, height), ground)
        draw = ImageDraw.Draw(sheet)
        text = (230, 235, 240, 255) if ground == DEEP_BLUE else (40, 50, 45, 255)
        y = 10
        heads = "drawn | frame A | frame B" + (" | rimmed A | rimmed B" if len(looks) > 1 else "")
        for state, cells in rows:
            draw.text((10, y), f"{state}: {heads} (SVG from the font, cairo, 3x)", fill=text)
            x = 10
            for c in cells:
                sheet.alpha_composite(c, (x, y + 20))
                x += c.width + 30
            y += max(c.height for c in cells) + 40
        sheet.convert("RGB").save(CHECK / name, optimize=True)


CHECKS = "--check" in sys.argv


def main() -> None:
    FONTS.mkdir(parents=True, exist_ok=True)
    for old in FONTS.glob("*.ttf"):
        old.unlink()
    sizes = {}
    rows: list = []
    geometry = {}
    for state in BIG + SMALL:
        geometry[state] = bake_panda(state, rows)
        sizes[f"panda {state}"] = (geometry[state]["plain"]["bytes"], geometry[state]["rim"]["bytes"])
    if CHECKS:
        CHECK.mkdir(parents=True, exist_ok=True)
        panda_svg_checks(geometry)
    settings: dict = {}

    def fitted(key, *args):
        total, label, setting = bake_fitting(*args)
        sizes[key], settings[key] = (total, label), setting

    for kind in KINDS:
        fitted(f"widget {kind}", f"Fx8{title(kind)}", 8, lambda u, k=kind: widget_frame(k, u), (250, 250), BUDGET["widget"])
        fitted(f"lock {kind}", f"FxLock4{title(kind)}", 4, lambda u, k=kind: lock_frame(k, u), (540, 158), BUDGET["lock"])
    for kind in ("snow", "rain"):
        fitted(f"island {kind}", f"FxIsland4{title(kind)}", 4, lambda u, k=kind: island_frame(k, u), (120, 120), BUDGET["island"])
    fitted("hearts", "Fx4Hearts", 4, hearts_frame, (60, 60), BUDGET["hearts"])
    for state in BIG + SMALL:
        sizes[f"panda {state} colours"] = (geometry[state]["colours"], geometry[state]["error"])
    if CHECKS:
        fx_check(settings)
    use_grid(2, None)
    for kinds in KIND_ELEMENTS.values():
        for name in kinds:
            element(name)
    sizes["element colours (0.5-pt sets)"] = dict(sorted(EL_CHOSEN.items()))
    write_geometry(geometry)
    if CHECKS:
        (CHECK / "font-sizes.json").write_text(json.dumps(sizes, indent=1, ensure_ascii=False) + "\n")
    for key, value in sizes.items():
        print(key, value)


def write_geometry(geometry: dict) -> None:
    lines = [
        "// GENERATED by tools/anim/bake.py. Do not edit; run the tool again.",
        "//",
        "// Where each animated panda's 1 fps glyph box sits on the static picture it replaces, as fractions",
        "// of that picture's square canvas: box = (left, top, side) with the timer's baseline taken at the",
        "// box's bottom edge; panda = the drawn panda's (left, top, right, bottom) on the static canvas.",
        "",
        "import CoreGraphics",
        "",
        "struct PandaGlyph {",
        "    let box: (x: CGFloat, y: CGFloat, side: CGFloat)",
        "    let panda: (x0: CGFloat, y0: CGFloat, x1: CGFloat, y1: CGFloat)",
        "}",
        "",
        "enum PandaGlyphs {",
        "    /// The states baked with two frames (BIG and SMALL in tools/anim/bake.py); every other state stays still.",
        "    static let moving: Set<String> = [" + ", ".join(f'"{s}"' for s in geometry) + "]",
        "",
    ]
    for look in ("plain", "rim"):
        if not geometry:                 # nothing moves: an empty dictionary is written [:] in Swift
            lines += [f"    static let {look}: [String: PandaGlyph] = [:]", ""]
            continue
        lines.append(f"    static let {look}: [String: PandaGlyph] = [")
        for state, g in geometry.items():
            b, p = g[look]["box"], g[look]["panda"]
            lines.append(f'        "{state}": PandaGlyph(box: ({b[0]:.5f}, {b[1]:.5f}, {b[2]:.5f}), '
                         f'panda: ({p[0]:.5f}, {p[1]:.5f}, {p[2]:.5f}, {p[3]:.5f})),')
        lines.append("    ]")
        lines.append("")
    lines[-1:] = ["}", ""]
    GEOMETRY.write_text("\n".join(lines))


if __name__ == "__main__":
    main()
