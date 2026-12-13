#!/usr/bin/env python3
"""Offline checks for the animation fonts (stdlib only, so CI needs nothing installed).

    python3 -I tools/anim/check_fonts.py [fonts folder]

- every font has an `SVG ` table and its file name is its PostScript name (FrameFonts.ready looks the
  file up by that name);
- every set is complete: Panda1/PandaRim1 for the moving states (read from Island/PandaGlyphs.swift), Fx8<Kind> 0–15, FxLock4<Kind> 0–7,
  FxIsland4 Snow/Rain 0–7, Fx4Hearts 0–7, plus Blink-Regular.otf;
- the budgets: a panda font ≤ 90 KB, a home-widget set ≤ 500 KB, a lock-card set ≤ 250 KB, an island set
  ≤ 80 KB, the hearts ≤ 80 KB, and the most one Live Activity can carry at once (rimmed panda + plain
  panda + one lock set + one island set + hearts + Blink) ≤ 1 MiB.
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def moving_states() -> tuple:
    """The states that have panda fonts, as tools/anim/bake.py last wrote them into
    Island/PandaGlyphs.swift: change BIG / SMALL there, bake again, and this follows."""
    try:
        text = (ROOT / "Island" / "PandaGlyphs.swift").read_text(encoding="utf-8")
    except OSError:
        return ()
    found = re.search(r"static let moving: Set<String> = \[(.*?)\]", text, re.S)
    return tuple(re.findall(r'"([^"]+)"', found.group(1))) if found else ()


MOVING = moving_states()
KINDS = ("snow", "petals", "seeds", "leaves", "rain", "stars", "fireworks")
KIB = 1024
BUDGET = {"panda": 90 * KIB, "widget": 500 * KIB, "lock": 250 * KIB, "island": 80 * KIB, "hearts": 80 * KIB,
          "activity": 1024 * KIB}


def title(name: str) -> str:
    return name[:1].upper() + name[1:]


def tables(data: bytes) -> dict[bytes, tuple[int, int]]:
    count = struct.unpack(">H", data[4:6])[0]
    out = {}
    for i in range(count):
        tag, _, offset, length = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
        out[tag] = (offset, length)
    return out


def postscript_name(data: bytes, directory) -> str | None:
    if b"name" not in directory:
        return None
    offset, _ = directory[b"name"]
    table = data[offset:]
    count, strings = struct.unpack(">HH", table[2:6])
    for i in range(count):
        platform, encoding, _, name_id, length, start = struct.unpack(">6H", table[6 + 12 * i:18 + 12 * i])
        if name_id == 6:
            raw = table[strings + start:strings + start + length]
            return raw.decode("utf-16-be") if platform in (0, 3) else raw.decode("latin-1")
    return None


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "Island/Animation/Fonts"
    errors: list[str] = []
    sizes: dict[str, int] = {}
    for path in sorted(folder.glob("*.ttf")) + sorted(folder.glob("*.otf")):
        data = path.read_bytes()
        directory = tables(data)
        if path.name != "Blink-Regular.otf" and b"SVG " not in directory:
            errors.append(f"{path.name}: no SVG table")
        if postscript_name(data, directory) != path.stem:
            errors.append(f"{path.name}: PostScript name is {postscript_name(data, directory)!r}")
        sizes[path.stem] = len(data)

    def total(names: list[str], label: str) -> int:
        missing = [n for n in names if n not in sizes]
        if missing:
            errors.append(f"{label}: missing {', '.join(missing)}")
        return sum(sizes.get(n, 0) for n in names)

    if "Blink-Regular" not in sizes:
        errors.append("Blink-Regular.otf is missing")
    report = []
    pandas = {}
    for state in MOVING:
        for family in ("Panda1", "PandaRim1"):
            name = f"{family}{title(state)}-Regular"
            size = total([name], name)
            pandas[name] = size
            if size > BUDGET["panda"]:
                errors.append(f"{name}: {size} bytes > {BUDGET['panda']}")
    report.append(f"pandas: {len(pandas)} fonts, largest {max(pandas.values(), default=0) / KIB:.1f} KiB")
    lock_sets, island_sets = [], []
    for kind in KINDS:
        widget = total([f"Fx8{title(kind)}{i}-Regular" for i in range(16)], f"widget {kind}")
        lock = total([f"FxLock4{title(kind)}{i}-Regular" for i in range(8)], f"lock {kind}")
        lock_sets.append(lock)
        report.append(f"{kind}: widget {widget / KIB:.0f} KiB, lock {lock / KIB:.0f} KiB")
        if widget > BUDGET["widget"]:
            errors.append(f"widget {kind}: {widget} bytes > {BUDGET['widget']}")
        if lock > BUDGET["lock"]:
            errors.append(f"lock {kind}: {lock} bytes > {BUDGET['lock']}")
    for kind in ("snow", "rain"):
        island = total([f"FxIsland4{title(kind)}{i}-Regular" for i in range(8)], f"island {kind}")
        island_sets.append(island)
        report.append(f"island {kind}: {island / KIB:.0f} KiB")
        if island > BUDGET["island"]:
            errors.append(f"island {kind}: {island} bytes > {BUDGET['island']}")
    hearts = total([f"Fx4Hearts{i}-Regular" for i in range(8)], "hearts")
    report.append(f"hearts: {hearts / KIB:.0f} KiB")
    if hearts > BUDGET["hearts"]:
        errors.append(f"hearts: {hearts} bytes > {BUDGET['hearts']}")
    rims = [v for k, v in pandas.items() if k.startswith("PandaRim1")]
    plains = [v for k, v in pandas.items() if k.startswith("Panda1")]
    worst = (max(rims, default=0) + max(plains, default=0) + max(lock_sets) + max(island_sets) + hearts
             + sizes.get("Blink-Regular", 0))
    report.append(f"worst one Live Activity: {worst / KIB:.0f} KiB")
    if worst > BUDGET["activity"]:
        errors.append(f"one Live Activity could carry {worst} bytes of fonts > {BUDGET['activity']}")
    expected = {f"{f}1{title(s)}-Regular" for s in MOVING for f in ("Panda", "PandaRim")}
    expected |= {f"Fx8{title(k)}{i}-Regular" for k in KINDS for i in range(16)}
    expected |= {f"FxLock4{title(k)}{i}-Regular" for k in KINDS for i in range(8)}
    expected |= {f"FxIsland4{k}{i}-Regular" for k in ("Snow", "Rain") for i in range(8)}
    expected |= {f"Fx4Hearts{i}-Regular" for i in range(8)} | {"Blink-Regular"}
    extra = sorted(set(sizes) - expected)
    if extra:
        errors.append(f"unexpected fonts: {', '.join(extra)}")
    report.append(f"all fonts: {len(sizes)}, {sum(sizes.values()) / KIB:.0f} KiB")
    print("\n".join(report))
    if errors:
        raise SystemExit("\n".join(f"ERROR: {e}" for e in errors))
    print("OK: SVG tables, names, sets and budgets")


if __name__ == "__main__":
    main()
