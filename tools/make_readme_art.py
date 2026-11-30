#!/usr/bin/env python3
"""Draws the README pictures (docs/*.svg) from the same art/ grids the island uses. All original.

    python3 tools/make_readme_art.py

docs/lockscreen.svg   the top of a phone: the island, a banner, the lock-screen card, and the title beside it
docs/moods.svg        the island pills in a row: one per sprite state, and the grey one
docs/sprite-*.svg     each compact sprite on its own (used nowhere by default; handy for issues and docs)
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART, OUT = ROOT / "art", ROOT / "docs"
OUT.mkdir(exist_ok=True)
palette = json.loads((ART / "palette.json").read_text())

INK = "#3f4d3c"
MUTE = "#75826f"
PALE = "#a2ad99"
CREAM = "#fbf8f0"
PAPER = "#fdfcf7"
RULE = "#dfe6d6"
EDGE = "#cfdac5"
PILL = "#141416"
CARD = "#2a2b2e"
GREEN = palette["g"]
CJK = "-apple-system, 'PingFang SC', 'Noto Sans CJK SC', 'Noto Sans SC', sans-serif"
LATIN = "Georgia, 'Iowan Old Style', serif"
MONO = "'SF Mono', Menlo, Consolas, monospace"


def grid(name):
    return [r for r in (ART / "pixels" / f"{name}.txt").read_text().split("\n") if r]


def grey(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    v = int(0.3 * r + 0.59 * g + 0.11 * b)
    v = 90 + v // 2  # lifted, so it reads on the dark pill like the extension's grey sprite
    return f"#{v:02x}{v:02x}{v:02x}"


def rects(rows, px, ox=0, oy=0, gray=False):
    out = []
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in palette:
                fill = grey(palette[ch]) if gray else palette[ch]
                out.append(f'<rect x="{ox + x * px:g}" y="{oy + y * px:g}" width="{px}" height="{px}" fill="{fill}"/>')
    return "".join(out)


def text(x, y, s, size, fill=INK, family=CJK, anchor="start", weight=None, spacing=None, opacity=None):
    extra = ""
    if weight:
        extra += f' font-weight="{weight}"'
    if spacing is not None:
        extra += f' letter-spacing="{spacing}"'
    if opacity is not None:
        extra += f' opacity="{opacity}"'
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{family}" font-size="{size}" '
            f'fill="{fill}"{extra}>{s}</text>')


def sprite_svg(name, px=6):
    rows = grid(name)
    w, h = len(rows[0]) * px, len(rows) * px
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'shape-rendering="crispEdges">\n{rects(rows, px)}\n</svg>\n')


def pill(x, y, state, px=1.2, gray=False, w=None, h=37):
    """A compact Dynamic Island: the compact grid on the left, the little dot on the right."""
    rows = grid(f"{state}-compact")
    sw, sh = len(rows[0]) * px, len(rows) * px
    w = w or sw + 62
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}" fill="{PILL}"/>',
           f'<g shape-rendering="crispEdges">{rects(rows, px, x + 14, y + (h - sh) / 2, gray)}</g>',
           f'<circle cx="{x + w - 18}" cy="{y + h / 2}" r="3.6" fill="{"#8e8e93" if gray else GREEN}"/>']
    return "".join(out)


def lockscreen():
    """The top of a phone with the three things on it, and the title and a few words to the right."""
    W, H = 960, 430
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
           '<defs>'
           '<linearGradient id="wall" x1="0" y1="0" x2="0.4" y2="1">'
           '<stop offset="0" stop-color="#e9f1e3"/><stop offset=".6" stop-color="#f3f1e6"/>'
           '<stop offset="1" stop-color="#f6e7e4"/></linearGradient>'
           '<clipPath id="phone"><rect x="40" y="26" width="330" height="440" rx="48"/></clipPath>'
           '</defs>',
           f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="22" fill="{CREAM}" stroke="{EDGE}" stroke-width="1.2"/>',
           # the phone, cut off by the card's bottom edge
           '<g clip-path="url(#phone)">',
           '<rect x="40" y="26" width="330" height="440" rx="48" fill="url(#wall)"/>',
           # a few soft shapes on the wallpaper
           '<circle cx="110" cy="330" r="70" fill="#dbe9d2" opacity="0.6"/>',
           '<circle cx="330" cy="140" r="56" fill="#f1dcd7" opacity="0.6"/>',
           '</g>',
           f'<rect x="40" y="26" width="330" height="440" rx="48" fill="none" stroke="#2d2f33" stroke-width="7"/>',
           # the island
           pill(205 - 63, 40, "happy", px=1.2, w=126, h=37),
           # the clock
           text(205, 160, "21:40", 64, "#3b4438", LATIN, "middle", spacing=1, opacity=0.9),
           text(205, 184, "11月30日 星期一", 13, "#6c7768", CJK, "middle", spacing=1),
           ]
    # the notification banner
    bx, by, bw, bh = 62, 206, 286, 66
    out += [f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="18" fill="#ffffff" opacity="0.86"/>',
            f'<rect x="{bx + 12}" y="{by + 13}" width="40" height="40" rx="10" fill="{GREEN}"/>',
            f'<g shape-rendering="crispEdges">{rects(grid("calm-compact"), 1.2, bx + 14, by + 15)}</g>',
            text(bx + 62, by + 27, "ISLAND WITHOUT PUSH", 9.5, "#7a847a", CJK, spacing=0.8),
            text(bx + bw - 14, by + 27, "现在", 10.5, "#7a847a", CJK, "end"),
            text(bx + 62, by + 49, "你好呀，吃饭了吗。", 14, "#1f261d", CJK),
            ]
    # the Live Activity card
    cx, cy, cw, ch_ = 62, 284, 286, 118
    rows = grid("happy-wide")
    px = 2.6
    sw, sh = len(rows[0]) * px, len(rows) * px
    out += [f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch_}" rx="22" fill="{PILL}" opacity="0.84"/>',
            f'<g shape-rendering="crispEdges">{rects(rows, px, cx + (cw - sw) / 2, cy + 16)}</g>',
            text(cx + cw / 2, cy + 16 + sh + 28, "开花啦。", 14, "#ffffff", CJK, "middle"),
            ]
    # the words beside the phone
    tx = 430
    out += [text(tx, 96, "Island", 46, INK, LATIN, spacing=1),
            text(tx, 142, "without push", 46, INK, LATIN, spacing=1),
            text(tx + 2, 176, "没有推送，也能有一座小岛", 17, MUTE, CJK, spacing=2),
            ]
    bullets = [("灵动岛", "收起来是一个小东西和一个绿点，按住展开有一句话。"),
               ("锁屏上的小卡片", "正式名字叫「实时活动」，不用解锁就能看见。"),
               ("像推送一样的通知", "服务器一有新话，锁屏上就弹出来。")]
    y = 222
    for head, body in bullets:
        out.append(f'<rect x="{tx}" y="{y - 11}" width="10" height="10" rx="2" fill="{GREEN}"/>')
        out.append(text(tx + 20, y, head, 14, INK, CJK, weight="600"))
        out.append(text(tx + 20, y + 20, body, 12.5, MUTE, CJK))
        y += 52
    # the facts, where a badge row would have been
    fy = H - 44
    for i, (k, v) in enumerate((("iOS", "16.2 以上"), ("Apple ID", "免费的就行"), ("推送", "一个都不用"), ("协议", "MIT"))):
        xx = tx + i * 126
        out.append(text(xx, fy, k, 10.5, PALE, CJK))
        out.append(text(xx, fy + 16, v, 12, MUTE, CJK))
    out.append("</svg>")
    return "\n".join(out)


def moods():
    """The island pills in a row: each sprite state with its line, and the grey one that means the App is gone."""
    W, H = 960, 150
    items = [("calm", "在呢。", False), ("happy", "开花啦。", False),
             ("upset", "今天不太想说话。", False), ("calm", "后台掉了，点开 App 看看。", True)]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
           f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="{PAPER}" stroke="{EDGE}" stroke-width="1.2"/>',
           text(24, 30, "岛上的几种样子，服务器一句话就换", 13, MUTE, CJK, spacing=1),
           text(W - 24, 30, "最后那个灰的不是坏了，是 App 真的不在了", 10.5, PALE, CJK, "end")]
    slot = (W - 48) / len(items)
    for i, (state, line, gray) in enumerate(items):
        px = 1.8
        pw = 30 * px + 70
        x = 24 + i * slot + (slot - pw) / 2
        out.append(pill(x, 52, state, px=px, gray=gray, w=pw, h=52))
        out.append(text(24 + i * slot + slot / 2, 128, line, 12, PALE if gray else INK, CJK, "middle"))
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    for state in ("calm", "happy", "upset"):
        (OUT / f"sprite-{state}.svg").write_text(sprite_svg(f"{state}-compact"))
    (OUT / "lockscreen.svg").write_text(lockscreen() + "\n")
    (OUT / "moods.svg").write_text(moods() + "\n")
    print("wrote", sorted(p.name for p in OUT.glob("*.svg")))
