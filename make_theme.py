#!/usr/bin/env python3
"""Generate the "Island Time" SmallTV theme clock: pixel art + theme.json.

An original castaway on a tiny island. Art is drawn at half resolution
(120x120 scene) and doubled with nearest-neighbour for a chunky pixel look.

    python3 make_theme.py            # writes ./source/ (the theme source folder)
"""
import json
import math
import random
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent / "source"
S = 2  # half-res -> screen scale

# ---------------------------------------------------------------- palette
P = {
    ".": None,
    "Y": (232, 192, 96),    # straw hat
    "y": (176, 128, 56),    # hat band / shade
    "S": (222, 156, 108),   # skin
    "s": (178, 112, 72),    # skin shade
    "E": (40, 24, 16),      # eye
    "B": (110, 62, 28),     # beard
    "P": (196, 72, 52),     # ragged red shorts
    "p": (140, 44, 34),     # shorts shade
    "W": (255, 255, 255),
    "K": (30, 20, 12),
}

# ---------------------------------------------------------------- sprites
# Half-res pixel sprites, facing right. One char = one half-res pixel.
STAND = """
...YYY...
.YYYYYYy.
...SSE...
...BBB...
..sBBBs..
.SSSSSSS.
.S.SSS.S.
.S.SSS.S.
...PPP...
...PpP...
...S.S...
...S.S...
..SS.SS..
"""

WALK_A = """
...YYY...
.YYYYYYy.
...SSE...
...BBB...
..sBBBs..
..SSSSS..
..SSSSS..
.S.SSS.S.
...PPP...
..PPpPP..
..S...S..
.S.....S.
SS.....SS
"""

WALK_B = """
...YYY...
.YYYYYYy.
...SSE...
...BBB...
..sBBBs..
..SSSSS..
.S.SSS.S.
...SSSS..
...PPP...
...PpP...
....S....
...SS....
...SSS...
"""

WAVE_A = """
S.......S
S.YYY...S
SYYYYYYyS
.S.SSE.S.
.S.BBB.S.
..SBBBS..
...SSS...
...SSS...
...PPP...
...PpP...
...S.S...
...S.S...
..SS.SS..
"""

WAVE_B = """
.........
..YYY....
SYYYYYYy.
S..SSE..S
.S.BBB.S.
..SBBBS..
...SSS...
...SSS...
...PPP...
..PPpPP..
..S...S..
.S.....S.
SS.....SS
"""

# arms forward, pushing the trunk (faces LEFT after flip)
PUSH = """
...YYY...
.YYYYYYy.
...SSE...
...BBB...
..sBBBSSS
..SSSSS.S
...SSS...
...SSS...
...PPP...
...PpP...
...S.S...
..S..S...
.SS..SS..
"""

DAZED = """
...YYY...
.YYYYYYy.
...EsE...
...BBB...
..sBBBs..
.SSSSSSS.
S..SSS..S
...SSS...
...PPP...
...PpP...
..S...S..
..S...S..
.SS...SS.
"""

SIT = """
..YYY.....
YYYYYYy...
..SSE.....
..BBB.....
..SSSSS...
..SSSSSSS.
..SSS.....
..PPPPPP..
..PPpPSSSS
......SSSS
"""

SLEEP = """
.......YYY.....
.SS...YYYYYy...
SSSSSSSSSSYYYY.
PPPPpPSSSSSBB..
SS..SSSS.......
"""


def grid(txt):
    rows = [r for r in txt.strip("\n").split("\n")]
    w = max(len(r) for r in rows)
    return [r.ljust(w, ".") for r in rows]


def blit(img, txt, x, y, flip=False):
    g = grid(txt)
    px = img.load()
    for j, row in enumerate(g):
        if flip:
            row = row[::-1]
        for i, ch in enumerate(row):
            c = P.get(ch)
            if c is None:
                continue
            xx, yy = x + i, y + j
            if 0 <= xx < img.width and 0 <= yy < img.height:
                px[xx, yy] = c + (255,)


def up(img):
    return img.resize((img.width * S, img.height * S), Image.NEAREST)


def save(img, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    up(img).save(path)


# ---------------------------------------------------------------- geometry
# Half-res scene coordinates.
HORIZON = 64
ISLAND_C = (60, 92)
ISLAND_R = (24, 7)
TRUNK_BASE = (44, 88)
CROWN = (36, 46)

# Castaway animation box (half-res), and island surface inside it.
BOX = (30, 44, 62, 48)           # x, y, w, h  -> screen (60, 88, 124, 96)
FEET_Y = 86 - BOX[1]             # sprite bottom row sits on the sand


def bx(x):
    return x - BOX[0]


def by(y):
    return y - BOX[1]


# ---------------------------------------------------------------- background
def draw_palm(d, night):
    trunk = (70, 52, 36) if night else (139, 90, 43)
    seg = (52, 38, 26) if night else (104, 66, 30)
    leaf = (30, 64, 44) if night else (46, 158, 74)
    leaf2 = (22, 48, 34) if night else (31, 122, 56)
    nut = (44, 30, 20) if night else (92, 58, 26)
    # curved trunk from base to crown
    x0, y0 = TRUNK_BASE
    x1, y1 = CROWN
    pts = []
    for i in range(0, 21):
        t = i / 20
        x = x0 + (x1 - x0) * t + math.sin(t * math.pi) * -3
        y = y0 + (y1 - y0) * t
        pts.append((x, y))
    for i, (x, y) in enumerate(pts):
        c = seg if i % 3 == 0 else trunk
        w = 2 if i > 10 else 3
        d.rectangle([round(x) - 1, round(y) - 1, round(x) - 1 + w - 1, round(y) + 1], fill=c)
    # fronds
    cx, cy = CROWN
    fronds = [(-16, 6), (-12, -4), (-4, -9), (6, -8), (14, -2), (17, 7), (-18, 13), (10, 12)]
    for k, (dx, dy) in enumerate(fronds):
        col = leaf if k % 2 == 0 else leaf2
        mx, my = cx + dx * 0.5, cy + dy * 0.5 - 4
        d.line([(cx, cy), (mx, my), (cx + dx, cy + dy)], fill=col, width=2)
        # droop tips
        d.point((cx + dx, cy + dy + 1), fill=col)
    # coconuts
    for (dx, dy) in [(-2, 2), (1, 3), (3, 1)]:
        d.rectangle([cx + dx, cy + dy, cx + dx + 1, cy + dy + 1], fill=nut)


def draw_island(d, night):
    sand = (122, 108, 78) if night else (242, 210, 139)
    sand2 = (96, 84, 60) if night else (214, 178, 106)
    wet = (70, 66, 60) if night else (190, 160, 100)
    cx, cy = ISLAND_C
    rx, ry = ISLAND_R
    d.ellipse([cx - rx - 2, cy - ry + 1, cx + rx + 2, cy + ry + 3], fill=wet)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=sand)
    d.ellipse([cx - rx + 4, cy, cx + rx - 2, cy + ry], fill=sand2)
    d.ellipse([cx - rx + 2, cy - ry, cx + rx - 4, cy + 2], fill=sand)
    # a few pebbles / shells
    for (x, y) in [(46, 90), (70, 89), (63, 94), (52, 95)]:
        d.point((x, y), fill=sand2)
    # SOS scratched in the sand
    sos = (190, 150, 90) if not night else (80, 70, 50)
    for i, ch in enumerate("SOS"):
        ox = 50 + i * 4
        if ch == "S":
            d.point([(ox + 1, 91), (ox, 92), (ox + 1, 93), (ox + 2, 94), (ox + 1, 95), (ox, 95)], fill=sos)
        else:
            d.point([(ox, 92), (ox, 93), (ox, 94), (ox + 2, 92), (ox + 2, 93), (ox + 2, 94),
                     (ox + 1, 91), (ox + 1, 95)], fill=sos)


def background(night):
    img = Image.new("RGBA", (120, 120))
    d = ImageDraw.Draw(img)
    if night:
        bands = [(10, 16, 40), (14, 22, 52), (20, 30, 66), (28, 40, 82), (38, 52, 98)]
        sea = (12, 30, 64)
        sea_hi = (26, 52, 96)
    else:
        bands = [(64, 160, 240), (88, 178, 246), (116, 196, 250), (148, 214, 252), (186, 232, 255)]
        sea = (26, 112, 196)
        sea_hi = (80, 160, 226)
    bh = HORIZON / len(bands)
    for i, c in enumerate(bands):
        d.rectangle([0, round(i * bh), 119, round((i + 1) * bh)], fill=c)
    d.rectangle([0, HORIZON, 119, 119], fill=sea)
    d.line([(0, HORIZON), (119, HORIZON)], fill=sea_hi)
    rnd = random.Random(7)
    # wave dashes
    for _ in range(60):
        x = rnd.randrange(0, 116)
        y = rnd.randrange(HORIZON + 3, 120)
        if abs(y - ISLAND_C[1]) < 10 and abs(x - ISLAND_C[0]) < 30:
            continue
        ln = 2 + (y - HORIZON) // 18
        d.line([(x, y), (x + ln, y)], fill=sea_hi)
    if night:
        # stars, kept out of the text boxes (half-res rects) so none reads as punctuation
        text_boxes = [(0, 0, 99, 28), (0, 26, 74, 39), (76, 26, 119, 39), (97, 3, 119, 24)]
        placed = 0
        while placed < 45:
            x, y = rnd.randrange(0, 120), rnd.randrange(0, HORIZON - 4)
            if any(x0 <= x <= x1 and y0 <= y <= y1 for (x0, y0, x1, y1) in text_boxes):
                continue
            c = rnd.choice([(255, 255, 255), (200, 210, 255), (255, 240, 200), (120, 140, 190)])
            d.point((x, y), fill=c)
            placed += 1
        # moon glint on the water: broken, wobbly dashes under the moon
        for k in range(7):
            y = HORIZON + 2 + k * 3
            w = 3 - k // 3
            off = [0, 1, -1, 1, 0, -1, 1][k]
            col = (150, 170, 210) if k < 4 else (90, 112, 160)
            d.line([(106 - w + off, y), (106 - 1 + off, y)], fill=col)
            d.line([(106 + 1 + off, y), (106 + w + off, y)], fill=col)
    return img


def overcast(night):
    """Full scene for overcast, rain, snow, fog and storms: grey sky, a cloud bank the
    rain falls from, and a greyer sea. The island and palm are drawn on top of it."""
    img = Image.new("RGBA", (120, 120))
    d = ImageDraw.Draw(img)
    if night:
        bands = [(16, 20, 30), (20, 25, 36), (25, 30, 42), (30, 36, 50), (36, 42, 56)]
        bank, bank_hi, bank_lo = (42, 48, 62), (58, 64, 80), (30, 34, 46)
        sea, sea_hi = (14, 24, 40), (30, 42, 62)
    else:
        bands = [(112, 128, 146), (124, 140, 158), (138, 152, 168), (152, 166, 180), (168, 180, 192)]
        bank, bank_hi, bank_lo = (102, 112, 128), (134, 146, 162), (82, 90, 104)
        sea, sea_hi = (58, 92, 124), (98, 130, 160)
    bh = HORIZON / len(bands)
    for i, c in enumerate(bands):
        d.rectangle([0, round(i * bh), 119, round((i + 1) * bh)], fill=c)
    d.rectangle([0, HORIZON, 119, 119], fill=sea)
    d.line([(0, HORIZON), (119, HORIZON)], fill=sea_hi)
    rnd = random.Random(11)
    for _ in range(70):
        x = rnd.randrange(0, 116)
        y = rnd.randrange(HORIZON + 3, 120)
        if abs(y - ISLAND_C[1]) < 10 and abs(x - ISLAND_C[0]) < 30:
            continue
        ln = 2 + (y - HORIZON) // 14
        d.line([(x, y), (x + ln, y)], fill=sea_hi)
    # the cloud bank: overlapping puffs along y 34-48, lit tops, dark undersides
    for x in range(-6, 126, 9):
        r = rnd.randrange(6, 10)
        y = 40 + rnd.randrange(-3, 3)
        d.ellipse([x - r, y - r, x + r, y + r], fill=bank)
        d.ellipse([x - r + 2, y - r, x + r - 3, y - r + 4], fill=bank_hi)
    for x in range(-2, 124, 7):
        r = rnd.randrange(4, 7)
        y = 47 + rnd.randrange(-1, 2)
        d.ellipse([x - r, y - r // 2, x + r, y + r // 2], fill=bank_lo)
    # a few wispy streaks higher up, kept clear of the text
    for (x, y, w) in [(4, 30, 16), (60, 31, 22), (92, 29, 14)]:
        d.line([(x, y), (x + w, y)], fill=bank_hi if not night else bank)
    return img


def foreground(night):
    img = Image.new("RGBA", (120, 120))
    d = ImageDraw.Draw(img)
    draw_island(d, night)
    draw_palm(d, night)
    return img


# ---------------------------------------------------------------- castaway frames
def box_img():
    return Image.new("RGBA", (BOX[2], BOX[3]))


def stand_y(sprite):
    return FEET_Y - len(grid(sprite)) + 1


def frames_fishing():
    out = []
    sx, sy = bx(64), FEET_Y - 9           # sitting sprite on the right of the island
    hand = (sx + 8, sy + 5)
    tip = (bx(87), by(58))
    bob = [0, 1, 0, 1, 0, 1, 2, 3]       # last frames: a bite!
    for f in range(8):
        img = box_img()
        d = ImageDraw.Draw(img)
        b = bob[f]
        t = (tip[0], tip[1] + (1 if b >= 2 else 0))
        d.line([hand, t], fill=(120, 80, 40))
        water_y = by(88) + (b if b < 2 else 2)
        d.line([t, (t[0], water_y)], fill=(230, 230, 230))
        d.point((t[0], water_y), fill=(230, 40, 40))
        if b >= 2:
            sp = 2 if b == 2 else 3
            d.point([(t[0] - sp, water_y), (t[0] + sp, water_y), (t[0] - 1, water_y - 2),
                     (t[0] + 1, water_y - 2), (t[0], water_y - 3)], fill=(220, 240, 255))
        blit(img, SIT, sx, sy + (0 if f % 4 else 0))
        if b == 3:
            blit(img, "W\nW\n.\nW", sx + 3, sy - 6)  # "!"
        out.append(img)
    return out


def frames_walk():
    out = []
    xs = [bx(50), bx(55), bx(60), bx(64), bx(60), bx(55), bx(50), bx(46)]
    left = [False, False, False, False, True, True, True, True]
    for f in range(8):
        img = box_img()
        spr = WALK_A if f % 2 == 0 else WALK_B
        blit(img, spr, xs[f], stand_y(spr), flip=left[f])
        out.append(img)
    return out


def frames_wave():
    out = []
    for f in range(8):
        img = box_img()
        spr = WAVE_A if f % 2 == 0 else WAVE_B
        hop = 2 if f % 2 == 0 else 0
        blit(img, spr, bx(62), stand_y(spr) - hop)
        if f in (2, 3, 6, 7):
            # "HEY!" speech puff
            d = ImageDraw.Draw(img)
            d.rectangle([bx(72), by(62), bx(84), by(68)], fill=(255, 255, 255, 255))
            d.polygon([(bx(73), by(68)), (bx(75), by(68)), (bx(72), by(71))], fill=(255, 255, 255, 255))
            # tiny "!!!"
            for k in range(3):
                d.line([(bx(75) + k * 3, by(63)), (bx(75) + k * 3, by(65))], fill=(200, 40, 40))
                d.point((bx(75) + k * 3, by(67)), fill=(200, 40, 40))
        out.append(img)
    return out


def frames_coconut():
    out = []
    px = bx(46)                      # just right of the trunk, facing left
    nut = (92, 58, 26)
    fall = [None, None, by(52), by(60), by(68), None, None, None]
    for f in range(8):
        img = box_img()
        d = ImageDraw.Draw(img)
        if f < 2:
            shake = f % 2
            blit(img, PUSH, px - shake, stand_y(PUSH), flip=True)
            # rustle marks by the crown
            for (dx, dy) in [(-10, -2), (12, 0), (-6, -8)]:
                cx, cy = bx(CROWN[0] + dx), by(CROWN[1] + dy)
                d.point([(cx, cy), (cx + (1 if shake else -1), cy - 1)], fill=(255, 255, 255))
        elif f < 5:
            blit(img, PUSH, px, stand_y(PUSH), flip=True)
            y = fall[f]
            hx = px + 4
            d.rectangle([hx, y, hx + 1, y + 1], fill=nut)
        else:
            blit(img, DAZED, px, stand_y(DAZED))
            # stars circling the head
            ang = (f - 5) * 2.1
            cx, cy = px + 4, stand_y(DAZED) - 2
            for k in range(3):
                a = ang + k * 2.1
                sxp, syp = cx + round(math.cos(a) * 6), cy + round(math.sin(a) * 2)
                d.point([(sxp, syp), (sxp - 1, syp), (sxp + 1, syp), (sxp, syp - 1), (sxp, syp + 1)],
                        fill=(255, 220, 60))
            # coconut lying on the sand
            d.rectangle([px + 10, FEET_Y - 1, px + 11, FEET_Y], fill=nut)
        out.append(img)
    return out


def frames_sleep():
    out = []
    zs = [(0, 0), (1, -3), (2, -6), (3, -9)]
    for f in range(4):
        img = box_img()
        blit(img, SLEEP, bx(50), FEET_Y - 4)
        d = ImageDraw.Draw(img)
        # rising "z"s
        for k in range(f % 4 + 1):
            ox, oy = zs[k]
            x, y = bx(64) + ox * 2, by(80) + oy
            if y < 1:
                continue
            col = (230, 230, 255)
            d.line([(x, y), (x + 2, y)], fill=col)
            d.point((x + 1, y + 1), fill=col)
            d.line([(x, y + 2), (x + 2, y + 2)], fill=col)
        out.append(img)
    return out


# ---------------------------------------------------------------- extras
def ship():
    img = Image.new("RGBA", (18, 10))
    d = ImageDraw.Draw(img)
    d.polygon([(0, 6), (17, 6), (15, 9), (2, 9)], fill=(60, 40, 30))      # hull
    d.rectangle([4, 3, 12, 5], fill=(235, 235, 235))                    # cabin
    d.rectangle([7, 0, 9, 2], fill=(200, 60, 50))                       # funnel
    d.point([(5, 4), (8, 4), (11, 4)], fill=(60, 120, 200))             # portholes
    return img


def gull_frames():
    a = Image.new("RGBA", (8, 4))
    b = Image.new("RGBA", (8, 4))
    w = (250, 250, 250)
    da, db = ImageDraw.Draw(a), ImageDraw.Draw(b)
    da.line([(0, 0), (2, 2), (3, 2)], fill=w); da.line([(4, 2), (5, 2), (7, 0)], fill=w)
    db.line([(0, 3), (2, 2), (3, 2)], fill=w); db.line([(4, 2), (5, 2), (7, 3)], fill=w)
    return [a, b]


def cloud(dark=False):
    img = Image.new("RGBA", (64, 14))
    d = ImageDraw.Draw(img)
    for (x, y, r) in [(8, 9, 5), (16, 6, 6), (26, 5, 7), (36, 7, 6), (46, 9, 5), (55, 10, 4)]:
        d.ellipse([x - r, y - r, x + r, y + r], fill=(120, 130, 146) if dark else (236, 240, 246))
    under = (88, 96, 110) if dark else (200, 210, 224)
    for (x, y, r) in [(14, 11, 4), (30, 11, 4), (44, 11, 4)]:
        d.ellipse([x - r, y - r, x + r, y + r], fill=under)
    d.rectangle([3, 11, 60, 13], fill=under)
    return img


def rain_frames():
    out = []
    rnd = random.Random(3)
    drops = [(rnd.randrange(0, 120), rnd.randrange(0, 80)) for _ in range(46)]
    for f in range(4):
        img = Image.new("RGBA", (120, 80))
        d = ImageDraw.Draw(img)
        for (x, y) in drops:
            yy = (y + f * 20) % 80
            xx = (x - f * 5) % 120
            d.line([(xx, yy), (xx - 1, yy + 3)], fill=(170, 200, 240))
        out.append(img)
    return out


def snow_frames():
    out = []
    rnd = random.Random(5)
    flakes = [(rnd.randrange(0, 120), rnd.randrange(0, 80)) for _ in range(40)]
    for f in range(4):
        img = Image.new("RGBA", (120, 80))
        d = ImageDraw.Draw(img)
        for k, (x, y) in enumerate(flakes):
            yy = (y + f * 5) % 80
            xx = (x + (1 if (f + k) % 4 < 2 else 0)) % 120
            d.point((xx, yy), fill=(255, 255, 255))
        out.append(img)
    return out


def foam_frames():
    out = []
    cx, cy = ISLAND_C
    for f in range(4):
        img = Image.new("RGBA", (60, 18))
        d = ImageDraw.Draw(img)
        ox, oy = cx - 30, cy - 9
        for k in range(28):
            a = (k / 28) * 2 * math.pi + f * 0.11
            if math.sin(a) < -0.3:          # skip the back (behind the island)
                continue
            r = 1 + (f + k) % 2
            x = cx + math.cos(a) * (ISLAND_R[0] + 3 + r) - ox
            y = cy + 2 + math.sin(a) * (ISLAND_R[1] + 2 + r * 0.5) - oy
            if (k + f) % 3:
                d.line([(x, y), (x + 1, y)], fill=(225, 240, 255, 230))
        out.append(img)
    return out


def moon_frames():
    """8 phases, 24x24 at full res (not doubled)."""
    out = []
    R = 10
    for k in range(8):
        img = Image.new("RGBA", (24, 24))
        px = img.load()
        phase = k / 8.0                     # 0 new, 0.5 full
        for yy in range(24):
            for xx in range(24):
                dx, dy = xx - 11.5, yy - 11.5
                if dx * dx + dy * dy > R * R:
                    continue
                # terminator x position on this row
                hw = math.sqrt(max(0, R * R - dy * dy))
                c = math.cos(phase * 2 * math.pi)       # 1 new, -1 full
                term = c * hw
                lit = (dx > term) if phase <= 0.5 else (dx < -term)
                if lit:
                    shade = (240, 236, 210) if (xx * 7 + yy * 3) % 11 else (210, 204, 178)
                    px[xx, yy] = shade + (255,)
                else:
                    px[xx, yy] = (40, 48, 80, 255)
        out.append(img)
    return out


# ---------------------------------------------------------------- theme.json
def scr(v):
    return v * S


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "images").mkdir(parents=True)

    save(background(False), OUT / "images/day.png")
    save(background(True), OUT / "images/night.png")
    save(foreground(False), OUT / "images/island-day.png")
    save(foreground(True), OUT / "images/island-night.png")
    save(ship(), OUT / "images/ship.png")
    save(cloud(), OUT / "images/cloud.png")
    save(cloud(dark=True), OUT / "images/cloud-dark.png")
    save(overcast(False), OUT / "images/overcast-day.png")
    save(overcast(True), OUT / "images/overcast-night.png")

    def anim(name, frames, double=True):
        d = OUT / "animations" / name
        d.mkdir(parents=True, exist_ok=True)
        for i, fr in enumerate(frames):
            (up(fr) if double else fr).save(d / f"{i:03d}.png")
        f0 = up(frames[0]) if double else frames[0]
        return f0.size

    day = frames_fishing() + frames_walk() + frames_wave() + frames_coconut()
    cw, ch = anim("castaway", day)
    anim("sleep", frames_sleep())
    gw, gh = anim("gull", gull_frames())
    rw, rh = anim("rain", rain_frames())
    anim("snow", snow_frames())
    fw, fh = anim("foam", foam_frames())
    mw, mh = anim("moon", moon_frames(), double=False)

    # Groups in "castaway": 0 fishing, 1 walk, 2 wave, 3 coconut.
    minute_stops = [
        {"at": 0, "frame": 0}, {"at": 10, "frame": 1}, {"at": 13, "frame": 0},
        {"at": 20, "frame": 3}, {"at": 21, "frame": 0}, {"at": 28, "frame": 1},
        {"at": 30, "frame": 2}, {"at": 31, "frame": 0}, {"at": 42, "frame": 1},
        {"at": 45, "frame": 0}, {"at": 50, "frame": 3}, {"at": 51, "frame": 0},
    ]
    NIGHT_H = [[0, 6], [22, 23]]          # he sleeps 22:00-06:59
    DARK_FALLBACK = [[0, 6], [19, 23]]    # sky when there is no weather data
    missing_only = {"source": "wx.day", "in": [[-99, -98]], "missing": True}

    rain_codes = [[51, 67], [80, 82], [95, 99]]
    snow_codes = [[71, 77], [85, 86]]
    cloud_codes = [[1, 2]]                 # partly cloudy: a white cloud drifts by
    overcast_codes = [[3, 3], [45, 99]]    # overcast, fog, drizzle, rain, snow, storms
    clear_codes = [[0, 2]]                 # sun or moon visible
    shadow = "#0b1420"

    def text(id_, x, y, value, size, color, anchor="top-left", bind=None):
        lay = [{"id": id_ + "-sh", "type": "text", "x": x + 2, "y": y + 2, "anchor": anchor,
                "value": value, "size": size, "color": shadow},
               {"id": id_, "type": "text", "x": x, "y": y, "anchor": anchor,
                "value": value, "size": size, "color": color}]
        if bind:
            lay[1]["bind"] = bind
        return lay

    moon_stops = [{"at": 0, "frame": 0}, {"at": 2, "frame": 1}, {"at": 6, "frame": 2},
                  {"at": 10, "frame": 3}, {"at": 13, "frame": 4}, {"at": 17, "frame": 5},
                  {"at": 21, "frame": 6}, {"at": 25, "frame": 7}, {"at": 28, "frame": 0}]

    def moon(id_, show):
        return {"id": id_, "type": "animation", "x": 200, "y": 14, "width": mw, "height": mh,
                "source": "animations/moon", "frames": 8, "fps": 1, "loop": True,
                "bind": {"frame": {"source": "time.moon", "stops": moon_stops}}, "show": show}

    layers = [
        {"id": "sky-day", "type": "image", "x": 0, "y": 0, "source": "images/day.png"},
        {"id": "sun-glow", "type": "shape", "shape": "circle", "x": 212, "y": 26, "radius": 15,
         "fill": "#ffe9a0", "show": [{"source": "wx.code", "in": clear_codes, "missing": True}]},
        {"id": "sun", "type": "shape", "shape": "circle", "x": 212, "y": 26, "radius": 11,
         "fill": "#ffd23f", "show": [{"source": "wx.code", "in": clear_codes, "missing": True}]},
        {"id": "sky-overcast", "type": "image", "x": 0, "y": 0, "source": "images/overcast-day.png",
         "show": [{"source": "wx.code", "in": overcast_codes}]},
        # Night sky: from the weather feed's is_day, or by the clock when there is no data.
        {"id": "sky-night", "type": "image", "x": 0, "y": 0, "source": "images/night.png",
         "show": [{"source": "wx.day", "in": [[0, 0]]}]},
        {"id": "sky-night-fb", "type": "image", "x": 0, "y": 0, "source": "images/night.png",
         "show": [missing_only, {"source": "time.hour", "in": DARK_FALLBACK}]},
        {"id": "sky-night-overcast", "type": "image", "x": 0, "y": 0, "source": "images/overcast-night.png",
         "show": [{"source": "wx.day", "in": [[0, 0]]}, {"source": "wx.code", "in": overcast_codes}]},
        moon("moon", [{"source": "wx.day", "in": [[0, 0]]}, {"source": "wx.code", "in": clear_codes}]),
        moon("moon-fb", [missing_only, {"source": "time.hour", "in": DARK_FALLBACK}]),
        {"id": "cloud", "type": "image", "x": -128, "y": 86, "source": "images/cloud.png",
         "bind": {"x": {"source": "time.minute", "input": [0, 59], "output": [-128, 240]}},
         "show": [{"source": "wx.code", "in": cloud_codes}]},
        {"id": "cloud-dark", "type": "image", "x": 240, "y": 66, "source": "images/cloud-dark.png",
         "bind": {"x": {"source": "time.minute", "input": [0, 59], "output": [240, -128]}},
         "show": [{"source": "wx.code", "in": overcast_codes}]},
        {"id": "ship", "type": "image", "x": -40, "y": scr(HORIZON) - 18, "source": "images/ship.png",
         "bind": {"x": {"source": "time.second", "input": [0, 59], "output": [-36, 240]}},
         "show": [{"source": "time.minute", "in": [[30, 30]]}]},
        {"id": "gull", "type": "animation", "x": 250, "y": 104, "width": gw, "height": gh,
         "source": "animations/gull", "frames": 2, "fps": 4, "loop": True,
         "bind": {"x": {"source": "time.second", "input": [0, 59], "output": [250, -20]}},
         "show": [{"source": "time.minute", "every": 5, "in": [[2, 2]]}]},
        {"id": "island-day", "type": "image", "x": 0, "y": 0, "source": "images/island-day.png"},
        {"id": "island-night", "type": "image", "x": 0, "y": 0, "source": "images/island-night.png",
         "show": [{"source": "wx.day", "in": [[0, 0]]}]},
        {"id": "island-night-fb", "type": "image", "x": 0, "y": 0, "source": "images/island-night.png",
         "show": [missing_only, {"source": "time.hour", "in": DARK_FALLBACK}]},
        {"id": "foam", "type": "animation", "x": scr(ISLAND_C[0] - 30), "y": scr(ISLAND_C[1] - 9),
         "width": fw, "height": fh, "source": "animations/foam", "frames": 4, "fps": 2, "loop": True},
        {"id": "castaway", "type": "animation", "x": scr(BOX[0]), "y": scr(BOX[1]), "width": cw,
         "height": ch, "source": "animations/castaway", "frames": 32, "fps": 3, "loop": True,
         "bind": {"frame": {"source": "time.minute", "stops": minute_stops, "group": 8}},
         "show": [{"source": "time.hour", "in": [[7, 21]], "missing": True}]},
        {"id": "sleeper", "type": "animation", "x": scr(BOX[0]), "y": scr(BOX[1]), "width": cw,
         "height": ch, "source": "animations/sleep", "frames": 4, "fps": 1, "loop": True,
         "show": [{"source": "time.hour", "in": NIGHT_H}]},
        {"id": "rain", "type": "animation", "x": 0, "y": 80, "width": rw, "height": rh,
         "source": "animations/rain", "frames": 4, "fps": 8, "loop": True,
         "show": [{"source": "wx.code", "in": rain_codes}]},
        {"id": "snow", "type": "animation", "x": 0, "y": 80, "width": rw, "height": rh,
         "source": "animations/snow", "frames": 4, "fps": 3, "loop": True,
         "show": [{"source": "wx.code", "in": snow_codes}]},
    ]
    layers += text("time", 10, 8, "{hh}:{MM}", 40, "#fffbe8")
    layers += text("ampm", 164, 32, "{AMPM}", 16, "#ffe08a")
    layers += text("date", 12, 56, "{WD} {DD} {MON}", 16, "#fff1c9")
    layers += text("temp", 230, 56, "{wx.temp}C", 16, "#ffffff", anchor="top-right", bind={
        "color": {"source": "wx.temp", "stops": [
            {"at": -50, "value": "#9fd8ff"}, {"at": 3, "value": "#ffffff"},
            {"at": 22, "value": "#ffd36b"}, {"at": 28, "value": "#ff8a65"}]}})

    theme = {
        "spec": 2,
        "theme": {"id": "island-time", "name": "Island Time", "author": "dotdavid", "version": "1.0.0"},
        "display": {"width": 240, "height": 240, "background": "#40a0f0"},
        "data": [{
            "id": "wx", "interval": 900, "insecureTls": True, "location": True,
            "url": "https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                   "&current=temperature_2m,weather_code,is_day",
            "fields": [{"id": "temp", "path": "current.temperature_2m", "decimals": 0},
                       {"id": "code", "path": "current.weather_code"},
                       {"id": "day", "path": "current.is_day"}]}],
        "layers": layers,
    }
    (OUT / "theme.json").write_text(json.dumps(theme, indent=2) + "\n")
    print(f"wrote {OUT} ({len(layers)} layers)")


if __name__ == "__main__":
    build()
