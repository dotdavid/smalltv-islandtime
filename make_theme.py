#!/usr/bin/env python3
"""Generate the "Island Time" SmallTV theme clock: pixel art + theme.json.

An original castaway on a tiny island. Art is drawn at half resolution
(120x120 scene) and doubled with nearest-neighbour for a chunky pixel look.

    python3 make_theme.py                      # sources/island-time/
    python3 make_theme.py --edition christmas  # sources/island-time-christmas/
    python3 make_theme.py --units f --clock 24 # sources/island-time-f-24h/
    python3 make_theme.py --demo               # sources/island-time-demo/ (every scene in two minutes)
    python3 make_theme.py --all                # every edition in every variant, and the demo
"""
import json
import math
import random
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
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
BOX = (44, 58, 47, 33)           # x, y, w, h  -> screen (88, 116, 94, 66); no bigger than the art needs
PALM_Y = 68                      # above this row things pass behind the palm
FEET_Y = 86 - BOX[1]             # sprite bottom row sits on the sand


# Frames per activity. Each frame is a file in the package, which holds at most 256 of them:
# six is what leaves room for thirty activities, the raft and the busiest edition's art.
GROUP = 6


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
    bob = [0, 1, 0, 1, 2, 3]       # last frames: a bite!
    for f in range(GROUP):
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
        blit(img, SIT, sx, sy)
        if b == 3:
            blit(img, "W\nW\n.\nW", sx + 3, sy - 6)  # "!"
        out.append(img)
    return out


def frames_walk():
    out = []
    xs = [bx(48), bx(55), bx(62), bx(64), bx(57), bx(50)]
    left = [False, False, False, True, True, True]
    for f in range(GROUP):
        img = box_img()
        spr = WALK_A if f % 2 == 0 else WALK_B
        blit(img, spr, xs[f], stand_y(spr), flip=left[f])
        out.append(img)
    return out


def frames_wave():
    out = []
    for f in range(GROUP):
        img = box_img()
        spr = WAVE_A if f % 2 == 0 else WAVE_B
        hop = 2 if f % 2 == 0 else 0
        blit(img, spr, bx(62), stand_y(spr) - hop)
        if f >= 2:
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
    fall = [None, None, by(60), by(68), None, None]   # out of the palm
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        if f < 2:
            blit(img, PUSH, px - f % 2, stand_y(PUSH), flip=True)
        elif f < 4:
            blit(img, PUSH, px, stand_y(PUSH), flip=True)
            y = fall[f]
            hx = px + 4
            if y is not None:
                d.rectangle([hx, y, hx + 1, y + 1], fill=nut)
        else:
            blit(img, DAZED, px, stand_y(DAZED))
            # stars circling the head
            ang = (f - 4) * 1.05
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



# ---------------------------------------------------------------- more activities
STAND_NOARM = """
...YYY...
.YYYYYYy.
...SSE...
...BBB...
..sBBBs..
.SSSSSS..
.S.SSS...
.S.SSS...
...PPP...
...PpP...
...S.S...
...S.S...
..SS.SS..
"""

ARMS_OUT = """
...YYY...
.YYYYYYy.
...SSE...
...BBB...
SSsBBBsSS
..SSSSS..
...SSS...
...SSS...
...PPP...
...PpP...
...S.S...
...S.S...
..SS.SS..
"""

YAWN = """
S.......S
S.YYY...S
SYYYYYYyS
.S.SSE.S.
.S.BKB.S.
..SBBBS..
...SSS...
...SSS...
...PPP...
...PpP...
...S.S...
...S.S...
..SS.SS..
"""

KNEEL_A = """
...YYY...
.YYYYYYy.
...SSE...
...BBB...
..sBBBSS.
..SSSS.S.
..SSSS...
..PPPP...
..PpSSS..
..SS.....
"""

KNEEL_B = """
...YYY...
.YYYYYYy.
...SSE...
...BBB...
..sBBBs..
..SSSSSSS
..SSSS...
..PPPP...
..PpSSS..
..SS.....
"""

LIE = """
.....S.........
.....S.........
.SE..S.........
SSBBSSSSSSPPPSS
.SBB.SSSS..SS.S
"""

NUT = (92, 58, 26)
FIRE_X = 70          # campfire centre (half-res scene x), on the right of the island


def kneel_y():
    return FEET_Y - 9


def frames_stretch():
    """Morning: stretch, arms up, a big yawn."""
    seq = [STAND, ARMS_OUT, YAWN, YAWN, WAVE_A, ARMS_OUT]
    out = []
    for spr in seq:
        img = box_img()
        blit(img, spr, bx(56), stand_y(spr))
        out.append(img)
    return out


def frames_breakfast():
    """Morning: bash a coconut on a rock, then drink from it."""
    out = []
    sx, sy = bx(52), FEET_Y - 9
    rock = (bx(63), by(83))
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        d.rectangle([rock[0], rock[1] + 1, rock[0] + 3, rock[1] + 3], fill=(128, 128, 136))
        d.point((rock[0] + 1, rock[1] + 1), fill=(170, 170, 178))
        blit(img, SIT, sx, sy)
        if f == 0:
            d.rectangle([sx + 8, sy + 1, sx + 9, sy + 2], fill=NUT)          # raised
        elif f == 1:
            d.rectangle([rock[0] + 1, rock[1] - 1, rock[0] + 2, rock[1]], fill=NUT)
            d.point([(rock[0] - 1, rock[1] - 2), (rock[0] + 4, rock[1] - 2)], fill=(255, 255, 255))
        elif f == 2:
            d.point([(rock[0], rock[1]), (rock[0] + 3, rock[1])], fill=NUT)   # cracked halves
            d.point([(rock[0] + 1, rock[1]), (rock[0] + 2, rock[1])], fill=(250, 250, 240))
            d.point([(rock[0] - 1, rock[1] - 2), (rock[0] + 4, rock[1] - 2), (rock[0] + 1, rock[1] - 3)],
                    fill=(255, 255, 255))
        elif f < 5:
            d.rectangle([sx + 5, sy + 1, sx + 6, sy + 2], fill=NUT)          # drinking
            d.point((sx + 5, sy + 1), fill=(250, 250, 240))
        else:
            d.point([(sx + 9, FEET_Y), (sx + 10, FEET_Y)], fill=NUT)          # empty shell
        out.append(img)
    return out


def frames_tally():
    """Morning: scratch another day onto the tally stone."""
    out = []
    sx = bx(60)
    stone = (bx(70), by(79))
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        d.rectangle([stone[0], stone[1], stone[0] + 14, stone[1] + 7], fill=(176, 176, 184))
        d.line([(stone[0], stone[1]), (stone[0] + 14, stone[1])], fill=(206, 206, 214))
        d.line([(stone[0], stone[1] + 7), (stone[0] + 14, stone[1] + 7)], fill=(136, 136, 146))
        mark = (56, 56, 68)
        for k in range(4):                          # one full gate: |||| struck through
            x = stone[0] + 2 + k * 2
            d.line([(x, stone[1] + 2), (x, stone[1] + 5)], fill=mark)
        d.line([(stone[0] + 1, stone[1] + 5), (stone[0] + 9, stone[1] + 2)], fill=mark)
        extra = min(2, 1 + f // 3)                 # the next gate grows
        for k in range(extra):
            x = stone[0] + 11 + k * 2
            d.line([(x, stone[1] + 2), (x, stone[1] + 5)], fill=mark)
        blit(img, KNEEL_A if f % 2 == 0 else KNEEL_B, sx, kneel_y())
        out.append(img)
    return out


def frames_raft():
    """Daytime: hammering together the next bit of the raft (which is moored off the beach, see raft_frames())."""
    out = []
    sx, sy = bx(60), stand_y(STAND_NOARM)
    wood, iron, bark, cut = (150, 100, 50), (90, 90, 100), (139, 90, 43), (212, 170, 110)
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        x0, y0 = bx(69), by(83)                    # a plank across two chocks
        for x in (x0 + 1, x0 + 9):
            d.rectangle([x, y0 + 2, x + 1, y0 + 3], fill=(96, 60, 28))
        d.rectangle([x0, y0, x0 + 12, y0 + 1], fill=bark)
        d.line([(x0, y0), (x0 + 12, y0)], fill=(170, 116, 60))
        d.line([(x0 + 12, y0), (x0 + 12, y0 + 1)], fill=cut)
        blit(img, STAND_NOARM, sx, sy)
        sh = (sx + 6, sy + 5)
        if f >= 4:                                 # break: wipe his brow
            d.line([sh, (sx + 6, sy + 3)], fill=P["S"])
            d.point((sx + 7, sy + 7), fill=P["S"])
        elif f % 2 == 0:                           # hammer up
            hand = (sx + 8, sy + 3)
            d.line([sh, hand], fill=P["S"])
            d.line([hand, (sx + 9, sy)], fill=wood)
            d.rectangle([sx + 8, sy - 1, sx + 10, sy - 1], fill=iron)
        else:                                      # hammer down on the plank
            hand = (sx + 9, sy + 6)
            d.line([sh, hand], fill=P["S"])
            d.line([hand, (sx + 11, sy + 8)], fill=wood)
            d.rectangle([sx + 11, sy + 8, sx + 12, sy + 9], fill=iron)
            d.point([(sx + 13, sy + 7), (sx + 14, sy + 8), (sx + 12, sy + 6)], fill=(255, 255, 255))
        out.append(img)
    return out


def frames_sandcastle():
    """Afternoon: patting a sandcastle into shape; the flag goes on at the end."""
    out = []
    sx = bx(52)
    cx0, cy0 = bx(62), by(84)
    wall, shade = (226, 190, 118), (196, 160, 92)
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        d.rectangle([cx0, cy0, cx0 + 8, cy0 + 2], fill=wall)
        d.line([(cx0, cy0 + 2), (cx0 + 8, cy0 + 2)], fill=shade)
        towers = [(cx0, 3), (cx0 + 3, 5), (cx0 + 6, 3)] if f >= 2 else [(cx0, 2), (cx0 + 6, 2)]
        for (tx, th) in towers:
            d.rectangle([tx, cy0 - th, tx + 2, cy0 - 1], fill=wall)
            d.point([(tx, cy0 - th - 1), (tx + 2, cy0 - th - 1)], fill=wall)
        if f >= 4:
            d.line([(cx0 + 4, cy0 - 9), (cx0 + 4, cy0 - 6)], fill=(90, 60, 30))
            d.line([(cx0 + 5, cy0 - 9), (cx0 + 6, cy0 - 8)], fill=(230, 50, 50))
            d.point((cx0 + 5, cy0 - 8), fill=(230, 50, 50))
        blit(img, KNEEL_A if f % 2 == 0 else KNEEL_B, sx, kneel_y())
        out.append(img)
    return out


def frames_juggle():
    """Afternoon: juggling three coconuts."""
    out = []
    sx, sy = bx(56), stand_y(ARMS_OUT)
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        blit(img, STAND_NOARM, sx, sy)
        up_side = f % 2
        # hands: one up, one down, alternating
        d.point((sx + 7, sy + (4 if up_side else 6)), fill=P["S"])
        d.point((sx + 1, sy + (6 if up_side else 4)), fill=P["S"])
        cx, cy = sx + 4, sy - 6
        for k in range(3):
            a = f * 2 * math.pi / 9 + k * 2 * math.pi / 3
            x, y = cx + round(math.cos(a) * 5), cy + round(math.sin(a) * 3)
            d.rectangle([x, y, x + 1, y + 1], fill=NUT)
        out.append(img)
    return out


def draw_fire(d, f):
    x0, y0 = bx(FIRE_X), by(86)
    f = (0, 1, 2, 3, 1, 2)[f % GROUP]                # four flames, in a loop of six
    d.line([(x0 - 3, y0), (x0 + 3, y0 - 1)], fill=(110, 70, 34))
    d.line([(x0 - 3, y0 - 1), (x0 + 3, y0)], fill=(110, 70, 34))
    heights = [[2, 4, 5, 3, 2], [3, 5, 4, 4, 1], [2, 3, 6, 3, 2], [1, 4, 5, 5, 2]][f]
    for i, h in enumerate(heights):
        x = x0 - 2 + i
        for j in range(h):
            y = y0 - 1 - j
            col = (220, 60, 30) if j < 1 else (250, 140, 30) if j < h - 1 else (255, 220, 80)
            d.point((x, y), fill=col)
    spark = [(x0 - 1, y0 - 8), (x0 + 2, y0 - 9), (x0, y0 - 10), (x0 + 1, y0 - 7)][f]
    d.point(spark, fill=(255, 230, 120))


def frames_campfire():
    """Evening: warming his hands by the fire."""
    out = []
    sx, sy = bx(56), FEET_Y - 9
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        draw_fire(d, f)
        blit(img, SIT, sx, sy)
        out.append(img)
    return out


def frames_roast():
    """Evening: a fish on a stick over the fire."""
    out = []
    sx, sy = bx(56), FEET_Y - 9
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        draw_fire(d, f)
        blit(img, SIT, sx, sy)
        tip = (bx(FIRE_X) + 1, by(77))
        d.line([(sx + 8, sy + 5), tip], fill=(130, 90, 50))
        flip = f // 3
        fish = (170, 180, 190) if not flip else (210, 140, 70)
        d.rectangle([tip[0] - 1, tip[1] + 1, tip[0] + 2, tip[1] + 2], fill=fish)
        d.point((tip[0] + 3, tip[1] + 1 + (f % 2)), fill=fish)
        if f % 3 == 2:
            d.point([(tip[0], tip[1] - 2), (tip[0] + 1, tip[1] - 4)], fill=(235, 235, 235))
        out.append(img)
    return out


def frames_stargaze():
    """Evening: lying back by the fire, pointing out the stars."""
    out = []
    lx, ly = bx(48), FEET_Y - 4
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        draw_fire(d, f)
        blit(img, LIE, lx, ly)
        blit(img, "YYY\n.y.", lx - 4, ly + 3)            # hat on the sand
        tx, ty = lx + 5, ly - 6
        if f % 2:
            d.point([(tx, ty), (tx - 1, ty), (tx + 1, ty), (tx, ty - 1), (tx, ty + 1)], fill=(255, 250, 200))
        else:
            d.point((tx, ty), fill=(255, 250, 200))
        out.append(img)
    return out


def frames_lunch_fish():
    """Lunch: a grilled fish, bite by bite, down to the bones, which go over his shoulder."""
    out = []
    sx, sy = bx(56), FEET_Y - 9
    cooked, crisp, bone = (252, 206, 92), (150, 84, 36), (245, 245, 235)
    body = [(1, 0), (2, 0), (3, 0), (4, 0), (0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1),
            (1, 2), (2, 2), (3, 2), (4, 2)]
    tail = [(6, 0), (6, 2), (7, 0), (7, 2), (6, 1)]
    bones = [(x, 1) for x in range(6)] + [(2, 0), (2, 2), (4, 0), (4, 2)]
    eaten = [0, 0, 2, 4, 6, None]             # columns gone, from the mouth end
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        blit(img, SIT, sx, sy)
        fx, fy = sx + 6, sy + 2
        if eaten[f] is None:                        # tossed away behind him
            d.line([(sx - 4, sy - 1), (sx - 1, sy - 4)], fill=bone)
            d.point([(sx - 4, sy - 3), (sx - 2, sy - 1), (sx - 5, sy), (sx - 5, sy - 2)], fill=bone)
        else:
            d.point([(fx + x, fy + y) for (x, y) in bones if x < eaten[f]], fill=bone)
            d.point([(fx + x, fy + y) for (x, y) in body if x >= eaten[f]], fill=cooked)
            d.point([(fx + x, fy + 1) for x in (2, 4) if x >= eaten[f]], fill=crisp)
            d.point([(fx + x, fy + y) for (x, y) in tail], fill=crisp)
            if f in (2, 3):                         # crumbs
                d.point([(sx + 5, sy + 6), (sx + 7, sy + 7)], fill=cooked)
        out.append(img)
    return out


def frames_lunch_coconut():
    """Lunch: a coconut with a straw and a paper umbrella, like the resort he isn't at."""
    out = []
    sx, sy = bx(56), FEET_Y - 9
    pink, pink2 = (255, 100, 150), (255, 210, 90)
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        blit(img, SIT, sx, sy)
        lift = 0 if f >= 4 else 1               # lowered for a contented sigh
        nx, ny = sx + 7, sy + 5 - lift
        d.rectangle([nx, ny, nx + 4, ny + 2], fill=NUT)
        d.line([(nx + 1, ny + 3), (nx + 3, ny + 3)], fill=(64, 40, 18))
        d.line([(nx, ny), (nx + 4, ny)], fill=(250, 250, 240))
        d.line([(nx + 1, ny - 1), (sx + 5, sy + 3)], fill=(240, 240, 240) if f % 2 else (230, 60, 60))
        d.line([(nx + 4, ny - 1), (nx + 4, ny - 3)], fill=(150, 110, 60))
        d.line([(nx + 2, ny - 3), (nx + 6, ny - 3)], fill=pink)
        d.point([(nx + 2, ny - 3), (nx + 6, ny - 3)], fill=pink2)
        d.line([(nx + 3, ny - 4), (nx + 5, ny - 4)], fill=pink2)
        if f >= 4:
            puff = f - 4
            d.point([(sx + 7 + puff, sy + 1 - puff), (sx + 8 + puff, sy - puff)], fill=(255, 255, 255))
        out.append(img)
    return out


CRAB_A = """
X.....X
X.K.K.X
.XXXXX.
.XXXXX.
X.X.X.X
"""

CRAB_B = """
.X...X.
X.K.K.X
.XXXXX.
.XXXXX.
.X.X.X.
"""


def frames_crab():
    """Afternoon: a crab sidles up, nips his toe and scuttles off."""
    out = []
    crab_x = [78, 72, 67, 66, 69, 75]
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        nipped = f in (3, 4)
        spr = WAVE_A if nipped else STAND
        sx, sy = bx(56), stand_y(spr) - (4 if f == 3 else 2 if f == 4 else 0)
        blit(img, spr, sx, sy)
        if nipped:
            blit(img, "W\nW\n.\nW", sx + 11, sy - 1)
        for j, row in enumerate(grid(CRAB_A if f % 2 else CRAB_B)):
            for i, ch in enumerate(row):
                if ch in "XK":
                    d.point((bx(crab_x[f]) + i, FEET_Y - 4 + j + (2 if crab_x[f] > 74 else 0)),
                            fill=(226, 74, 44) if ch == "X" else (30, 20, 12))
        out.append(img)
    return out


def frames_bottle():
    """Afternoon: a message in a bottle, flung out to sea."""
    out = []
    sx, sy = bx(64), stand_y(STAND_NOARM)
    glass, paper, cork = (90, 200, 150), (250, 244, 214), (150, 100, 50)
    hands = [(8, 7), (0, 1), (8, 2), (8, 4), (7, 7), (7, 7)]
    flight = {2: (76, 68), 3: (84, 73)}
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        blit(img, STAND_NOARM, sx, sy)
        hand = (sx + hands[f][0], sy + hands[f][1])
        d.line([(sx + (2 if f == 1 else 6), sy + 5), hand], fill=P["S"])
        pos = (hand[0], hand[1] - 3) if f < 2 else (bx(flight[f][0]), by(flight[f][1])) if f in flight else None
        if pos:
            x, y = pos
            if f == 2:                               # tumbling end over end
                d.rectangle([x, y, x + 3, y + 1], fill=glass)
                d.point([(x + 1, y), (x + 2, y)], fill=paper)
                d.point((x + 4, y), fill=cork)
            else:
                d.rectangle([x, y, x + 1, y + 2], fill=glass)
                d.point((x, y + 1), fill=paper)
                d.point((x, y - 1), fill=cork)
        elif f == 4:                                 # splash
            x, y = bx(87), by(88)
            d.point([(x - 2, y), (x + 2, y), (x - 1, y - 2), (x + 1, y - 2), (x, y - 4), (x - 2, y - 3),
                     (x + 2, y - 3)], fill=(220, 240, 255))
        else:                                        # and it bobs there
            x, y = bx(87), by(88)
            d.rectangle([x, y - 2, x + 1, y - 1], fill=glass)
            d.point((x, y - 3), fill=cork)
            d.line([(x - 1, y), (x + 2, y)], fill=(220, 240, 255))
        out.append(img)
    return out


NOTE = """
.XX
.X.
XX.
"""


def frames_ukulele():
    """Evening: a tune on a home-made ukulele by the fire."""
    out = []
    sx, sy = bx(54), FEET_Y - 9
    wood, neck = (190, 120, 56), (110, 68, 32)
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        draw_fire(d, f)
        blit(img, SIT, sx, sy)
        d.line([(sx + 6, sy + 5), (sx + 10, sy + 1)], fill=neck)
        d.point([(sx + 10, sy), (sx + 11, sy + 1)], fill=neck)
        d.rectangle([sx + 2, sy + 5, sx + 6, sy + 7], fill=wood)
        d.point((sx + 4, sy + 6), fill=(40, 24, 16))
        d.point((sx + 9, sy + 2), fill=P["S"])                        # fretting hand
        d.point((sx + 4, sy + (5 if f % 2 else 7)), fill=P["S"])      # strumming hand
        for k, col in enumerate([(255, 235, 140), (160, 220, 255)]):   # notes drifting up
            age = (f + k * 3) % GROUP
            nx, ny = sx - 3 + k * 4 + (age // 2) % 2, sy - 3 - age
            for j, row in enumerate(grid(NOTE)):
                for i, ch in enumerate(row):
                    if ch == "X":
                        d.point((nx + i, ny + j), fill=col)
        out.append(img)
    return out


CRAB_COLORS = {"X": (226, 74, 44), "K": (30, 20, 12)}
FOAMY, DROP = (245, 250, 255), (220, 240, 255)
BANG = "W\nW\n.\nW"


def top_rows(txt, n):
    """The first n rows of a sprite: what shows of him when the rest is under water."""
    return "\n".join(grid(txt)[:n])


def ripple(d, x, y, w, f):
    """The waterline round something w wide standing in the sea."""
    d.line([(x - 1 - f % 2, y), (x + w + f % 2, y)], fill=DROP)
    d.point([(x - 3, y + 1), (x + w + 2, y + 1)] if f % 2 else [(x, y + 1), (x + w - 1, y + 1)], fill=(120, 184, 236))


def frames_shave():
    """Morning: a shave with a seashell. It lasts about a second."""
    out = []
    sx, sy = bx(58), stand_y(STAND_NOARM)
    beard = [(3, 3), (4, 3), (5, 3), (3, 4), (4, 4), (5, 4)]
    hands = [(7, 4), (7, 3), (7, 4), (7, 3), (7, 7), (7, 7)]
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        blit(img, STAND_NOARM, sx, sy)
        lather = [6, 6, 4, 2, 0, 0][f]                # scraped off from the front
        for k, (x, y) in enumerate(sorted(beard)):
            if f < 5:
                d.point((sx + x, sy + y), fill=FOAMY if k < lather else P["S"])
        if f < 2:
            d.point([(sx + 2, sy + 4), (sx + 6, sy + 4)], fill=FOAMY)
        hand = (sx + hands[f][0], sy + hands[f][1])
        d.line([(sx + 6, sy + 5), hand], fill=P["S"])
        if f < 4:                                     # the shell
            d.rectangle([hand[0], hand[1] - 1, hand[0] + 1, hand[1]], fill=(255, 190, 200))
            d.point((hand[0] + 1, hand[1] - 2), fill=(255, 226, 230))
        if f in (2, 3):                               # flecks of lather
            d.point([(sx + 9, sy + 5 + f), (sx + 8, sy + 8 + f)], fill=FOAMY)
        if f == 4:                                    # smooth!
            for (x, y) in ((sx + 10, sy + 1), (sx - 2, sy + 4)):
                d.point([(x, y), (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)], fill=(255, 250, 200))
        if f == 5:                                    # and straight back again
            blit(img, BANG, sx + 11, sy - 1)
        out.append(img)
    return out


def frames_jog():
    """Morning: laps of the island, in a sweat."""
    out = []
    laps = [(47, 1), (57, 1), (67, 1), (70, -1), (60, -2), (50, -1)]     # out along the front, home along the back
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        x, dy = laps[f]
        left = f >= 3
        spr = WALK_A if f % 2 else WALK_B
        sx, sy = bx(x), stand_y(spr) + dy
        blit(img, spr, sx, sy, flip=left)
        back = (sx + 10) if left else (sx - 2)
        way = 1 if left else -1
        if f != 0:
            d.point([(back, sy + 1), (back + 2 * way, sy + 3), (back + way, sy - 1)], fill=(150, 214, 255))
            d.point([(back, sy + 12), (back + 2 * way, sy + 11), (back + 3 * way, sy + 12)], fill=(226, 190, 118))
        out.append(img)
    return out


def frames_wash():
    """Morning: a good scrub in the sea, his hat left on the sand."""
    out = []
    sx, sy = bx(79), by(75)          # off the back of the beach, where it is all sea
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        blit(img, "..YYY..\nYYYYYYy", bx(66), by(85))
        spr = WAVE_A if f % 2 else WAVE_B
        top = sy + (1 if f % 2 else 0)
        blit(img, top_rows(spr, 9 if f % 2 else 10), sx, top)
        d.rectangle([sx + 1, top, sx + 7, top + 2], fill=(0, 0, 0, 0))     # bare head
        d.line([(sx + 3, top + 1), (sx + 5, top + 1)], fill=P["B"])
        d.line([(sx + 3, top + 2), (sx + 5, top + 2)], fill=P["S"])
        d.point((sx + 5, top + 2), fill=P["E"])
        suds = [(3, 0), (4, 0), (5, 0), (2, 1), (4, -1)][:2 + f] if f < 5 else []
        d.point([(sx + x, top + y) for (x, y) in suds], fill=FOAMY)
        if f < 5:
            for k in range(2):                                             # bubbles floating off
                d.point((sx - 1 - (f + k) % 3, sy - 1 - (f + 2 * k) % 5), fill=FOAMY)
        else:                                                              # rinse
            d.point([(sx + x, top + y) for (x, y) in ((1, 0), (7, 0), (2, -2), (6, -2), (4, -1), (0, 2), (8, 2))],
                    fill=DROP)
        ripple(d, sx, by(85), 9, f)
        out.append(img)
    return out


def frames_snorkel():
    """Daytime: snorkelling, and what came up with him."""
    out = []
    glass, rim, tube, star = (150, 230, 255), (40, 70, 110), (255, 150, 40), (255, 120, 90)
    line = by(85)
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        if f in (0, 4, 5):                            # head up: mask, beard and snorkel
            x, y = bx(76 if f == 0 else 81), line - (5 if f != 4 else 6)
            d.rectangle([x + 1, y, x + 5, y + 4], fill=P["S"])
            d.line([(x + 1, y), (x + 5, y)], fill=P["B"])
            d.rectangle([x + 3, y + 1, x + 6, y + 2], fill=rim)
            d.line([(x + 4, y + 1), (x + 5, y + 1)], fill=glass)
            d.rectangle([x + 2, y + 3, x + 5, y + 4], fill=P["B"])
            d.line([(x, y - 3), (x, y + 2)], fill=tube)
            d.point((x + 1, y + 3), fill=tube)
            if f >= 4:                                # a starfish on his head
                d.line([(x + 1, y - 2), (x + 5, y - 2)], fill=star)
                d.point([(x + 3, y - 4), (x + 3, y - 3), (x + 2, y - 1), (x + 4, y - 1)], fill=star)
            if f == 5:
                blit(img, BANG, x + 8, y - 4)
            ripple(d, x, line, 7, f)
        elif f == 1:                                  # down he goes
            x = bx(77)
            d.line([(x + 1, line - 5), (x + 1, line - 1)], fill=P["S"])
            d.line([(x + 4, line - 4), (x + 4, line - 1)], fill=P["S"])
            d.line([(x + 1, line - 6), (x + 3, line - 6)], fill=tube)          # flippers
            d.line([(x + 4, line - 5), (x + 6, line - 5)], fill=tube)
            d.point([(x - 2, line - 2), (x + 7, line - 2), (x - 1, line - 4), (x + 8, line - 3)], fill=DROP)
            ripple(d, x, line, 6, f)
        else:                                         # only the snorkel shows
            x = bx(79 + (f - 2) * 4)
            d.line([(x, line - 4), (x, line)], fill=tube)
            d.point((x, line - 4), fill=(255, 255, 255))
            d.point([(x + 2, line - 5 - f % 2), (x + 1, line - 7)], fill=DROP)
            ripple(d, x - 1, line, 3, f)
        out.append(img)
    return out


PELICAN_A = """
.w......w...
.ww....ww...
..wwwwww....
OO.wWWWW....
.OWWWWWWWw..
"""

PELICAN_B = """
............
.WW.........
OKWWWWWWWw..
OO.wwwwww...
.O..ww......
"""


def frames_pelican():
    """Daytime: the best fish of the week, for a moment."""
    out = []
    birds = {1: (78, 59), 2: (66, 66), 3: (55, 61), 4: (45, 58)}
    colors = {"W": (250, 250, 250), "w": (150, 158, 172), "O": (255, 160, 50), "K": (30, 20, 12)}
    fish, fin = (120, 220, 210), (60, 160, 170)

    def draw_fish(d, x, y):
        d.rectangle([x, y, x + 4, y + 1], fill=fish)
        d.point([(x + 5, y - 1), (x + 5, y + 2), (x + 5, y), (x + 2, y - 1)], fill=fin)
        d.point((x, y), fill=(30, 20, 12))
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        robbed = f in (3, 4)                          # the moment it is out of his hand
        spr = STAND_NOARM if f < 3 else WAVE_A if robbed else STAND
        sx, sy = bx(56), stand_y(spr) - (2 if f == 3 else 0)
        blit(img, spr, sx, sy)
        if f < 3:                                     # held up for all to see
            d.line([(sx + 6, sy + 5), (sx + 9, sy + 1)], fill=P["S"])
        if f < 2:
            draw_fish(d, sx + 8, sy - 1)
        if f in birds:
            x, y = bx(birds[f][0]), by(birds[f][1])
            if f in (2, 3, 4):                        # in its bill now
                draw_fish(d, x - 1, y + 5)
            sprite(d, PELICAN_A if f % 2 else PELICAN_B, x, y, colors)
        if robbed:
            blit(img, BANG, sx + 11, sy - 1)
        out.append(img)
    return out


def draw_kite(d, kx, ky, f):
    red, yellow, tail = (238, 70, 80), (255, 214, 80), (255, 255, 255)
    for j, w in enumerate((0, 1, 2, 3, 2, 1, 1, 0)):
        d.line([(kx - w, ky - 3 + j), (kx, ky - 3 + j)], fill=red)
        d.line([(kx, ky - 3 + j), (kx + w, ky - 3 + j)], fill=yellow)
    for k in range(4):                                                        # a tail that wriggles
        d.point((kx + 1 + k + (f + k) % 2, ky + 5 + k), fill=tail if k % 2 else red)


def frames_kite():
    """Daytime: flying a kite made of a spare shirt."""
    out = []
    drift = [(0, 0), (1, 1), (2, 2), (3, 1), (2, 0), (1, 0)]
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        sx, sy = bx(54), stand_y(STAND_NOARM)
        blit(img, STAND_NOARM, sx, sy)
        hand = (sx + 8, sy + 3 + f % 2)
        d.line([(sx + 6, sy + 5), hand], fill=P["S"])
        kx, ky = bx(78) + drift[f][0], by(62) + drift[f][1]
        mid = ((hand[0] + kx) // 2, (hand[1] + ky) // 2 + 2)                  # the string sags
        d.line([hand, mid, (kx, ky)], fill=(236, 236, 236))
        draw_kite(d, kx, ky, f)
        out.append(img)
    return out


def frames_kite_lost():
    """Easter egg, on windy days: the kite pulls, the string snaps, and that was a good shirt."""
    out = []
    string, gust = (236, 236, 236), (214, 236, 250)
    kites = [(74, 65), (77, 64), (81, 63), (86, 62), None, None]
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        for k, (x, y, w) in enumerate([(50, 63, 9), (63, 70, 11), (72, 77, 8)]):     # the wind
            if f < 5:
                x = bx(x + (f * 5 + k * 3) % 12)
                d.line([(x, by(y)), (x + w, by(y))], fill=gust)
        lost = f in (2, 3)
        spr = STAND_NOARM if not lost else WAVE_A
        sx, sy = bx(54) + (2 if f == 1 else 0), stand_y(spr) - (3 if f == 1 else 0)   # nearly takes him too
        blit(img, spr, sx, sy)
        hand = (sx + 8, sy + (2 if f < 2 else 7))
        if not lost:
            d.line([(sx + 6, sy + 5), hand], fill=P["S"])
        if kites[f]:
            kx, ky = bx(kites[f][0]), by(kites[f][1])
            if f < 2:
                d.line([hand, (kx, ky)], fill=string)                                 # taut
            else:
                d.line([(kx, ky + 5), (kx - 4, ky + 8), (kx - 6, ky + 7)], fill=string)
            draw_kite(d, kx, ky, f)
        if lost:
            blit(img, BANG, sx + 11, sy - 1)
        elif f >= 4:                                                                  # what is left of it
            d.line([hand, (hand[0] + 1, hand[1] + 4)], fill=string)
        out.append(img)
    return out


TURTLE_A = """
...GGG....
..GgGgG.TT
.GGGGGGGTK
TTTTTTTTT.
.T....T...
"""

TURTLE_B = """
...GGG....
..GgGgG...
.GGGGGGGTT
TTTTTTTTTK
..T..T....
"""


def frames_turtle():
    """Daytime: a turtle comes ashore to have its shell patted."""
    out = []
    xs = [80, 75, 70, 70, 70, 75]
    colors = {"G": (62, 142, 76), "g": (140, 200, 96), "T": (170, 190, 100), "K": (30, 20, 12)}
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        near = f in (2, 3, 4)
        spr = (KNEEL_B if f % 2 else KNEEL_A) if near else WAVE_A if f in (0, 5) and f % 2 else STAND
        blit(img, spr, bx(60), kneel_y() if near else stand_y(spr))
        flipped = "\n".join(r[::-1] for r in grid(TURTLE_A if f % 2 == 0 else TURTLE_B))
        x = bx(xs[f])
        sprite(d, flipped if f < 5 else TURTLE_B, x, FEET_Y - 4 + (2 if xs[f] > 78 else 1 if xs[f] > 72 else 0), colors)
        if f in (3, 4):
            hx, hy = bx(72), by(78 if f == 3 else 76)
            sprite(d, "X.X\nXXX\n.X.", hx, hy, {"X": (255, 90, 130)})
        out.append(img)
    return out


def frames_boot():
    """Daytime: a big one! No, a boot. With a lodger."""
    out = []
    sx, sy = bx(64), FEET_Y - 9
    hand = (sx + 8, sy + 5)
    leather, sole = (134, 92, 60), (60, 42, 32)
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        strain = f < 2
        tip = (bx(87), by(66 if f == 1 else 62 if f == 0 else 60))
        mid = (bx(81), by(67 if strain else 68))
        d.line([hand, mid, tip], fill=(120, 80, 40))
        water = by(88)
        blit(img, SIT, sx - (1 if f == 1 else 0), sy)
        x = tip[0] - 1
        if strain:                                    # it's fighting back
            d.line([tip, (tip[0], water)], fill=(230, 230, 230))
            d.point([(tip[0] - 2, water), (tip[0] + 2, water), (tip[0] - 1, water - 2), (tip[0] + 1, water - 2 - f)],
                    fill=DROP)
        else:
            y = by(82) if f == 2 else by(74)
            d.line([tip, (tip[0], y)], fill=(230, 230, 230))
            d.rectangle([x, y, x + 2, y + 3], fill=leather)
            d.rectangle([x - 2, y + 3, x + 2, y + 4], fill=leather)
            d.line([(x - 2, y + 5), (x + 2, y + 5)], fill=sole)
            d.line([(x, y), (x + 2, y)], fill=(176, 130, 90))
            d.point([(x - 1, y + 7 + f % 3), (x + 1, y + 6 + (f + 1) % 3)], fill=DROP)
            if f == 5:                                # someone was living in it
                d.rectangle([x, y - 2, x + 2, y - 1], fill=CRAB_COLORS["X"])
                d.point([(x - 1, y - 3), (x + 3, y - 3)], fill=CRAB_COLORS["X"])
                d.point([(x, y - 2), (x + 2, y - 2)], fill=(255, 255, 255))
        if f in (1, 5):
            blit(img, BANG, sx + 3, sy - 6)
        out.append(img)
    return out


def frames_phone():
    """Daytime: the coconut is ringing. It's for him."""
    out = []
    white, ink = (255, 255, 255), (60, 70, 90)
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        gx, gy = bx(69), FEET_Y - 1
        d.rectangle([gx, gy, gx + 2, gy + 1], fill=NUT)                       # the half on the sand
        if f < 2:                                     # ring ring
            sx, sy = bx(56), stand_y(STAND)
            blit(img, STAND, sx, sy)
            j = f % 2
            d.rectangle([gx - 1 + j, gy - 2, gx + 2 + j, gy - 1], fill=NUT)
            d.point((gx + j, gy - 2), fill=(140, 96, 54))
            for k in (0, 1):
                y = gy - 3 - k * 2 + j
                d.point([(gx - 3 - k, y), (gx + 5 + k, y), (gx + 1, y - 2)],
                        fill=(255, 230, 110))
        else:                                         # and it never stops talking
            sx, sy = bx(56), stand_y(STAND_NOARM)
            blit(img, STAND_NOARM, sx, sy)
            d.line([(sx + 6, sy + 5), (sx + 7, sy + 4)], fill=P["S"])
            d.rectangle([sx + 6, sy + 2, sx + 7, sy + 3], fill=NUT)
            for k in range(6):                                                # a curly vine for a cord
                d.point((sx + 8 + k, sy + 5 + k + (k + f) % 2), fill=(70, 150, 70))
            bx0, by0 = sx + 11, sy - 7
            d.rectangle([bx0, by0, bx0 + 12, by0 + 6], fill=white)
            d.polygon([(bx0 + 1, by0 + 6), (bx0 + 3, by0 + 6), (bx0 - 1, by0 + 9)], fill=white)
            if f == 5:
                for k in range(3):
                    d.point((bx0 + 3 + k * 3, by0 + 3), fill=ink)
            else:
                for k, w in enumerate(((8, 5), (5, 8), (7, 7))[f - 2]):
                    d.line([(bx0 + 2, by0 + 2 + k * 2), (bx0 + 2 + w, by0 + 2 + k * 2)], fill=ink)
        out.append(img)
    return out


def frames_dance():
    """Evening: dancing by the fire, since nobody is watching."""
    out = []
    moves = [(WAVE_A, 54, 2, False), (WAVE_B, 52, 0, False), (ARMS_OUT, 50, 1, False),
             (WAVE_A, 50, 2, True), (WAVE_B, 52, 0, True), (ARMS_OUT, 54, 1, True)]
    for f, (spr, x, hop, flip) in enumerate(moves):
        img = box_img()
        d = ImageDraw.Draw(img)
        draw_fire(d, f)
        blit(img, spr, bx(x), stand_y(spr) - hop, flip=flip)
        for k, col in enumerate([(255, 235, 140), (255, 170, 210)]):
            age = (f + k * 3) % GROUP
            sprite(d, NOTE, bx(64) + k * 11 + age % 2, by(74) - age * 2, {"X": col})
        out.append(img)
    return out


def frames_fireflies():
    """Evening: fireflies, and one that likes his hat."""
    out = []
    sx, sy = bx(58), FEET_Y - 9
    glow, dim = (236, 255, 110), (120, 170, 60)
    paths = [((70, 80), (72, 78), (74, 79), (75, 81), (73, 83), (71, 82)),
             ((50, 74), (51, 72), (53, 71), (54, 73), (52, 75), (51, 75)),
             ((80, 72), (79, 74), (77, 74), (76, 72), (77, 70), (79, 70)),
             ((66, 68), (65, 70), (67, 71), (69, 70), (69, 68), (67, 67)),
             ((52, 83), (53, 82), (54, 83), (54, 84), (53, 85), (52, 84))]
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        blit(img, SIT, sx, sy)
        for k, path in enumerate(paths):
            x, y = bx(path[f][0]), by(path[f][1])
            if (f + k) % 3 == 2:                      # they blink
                d.point((x, y), fill=dim)
            else:
                d.point([(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)], fill=dim)
                d.point((x, y), fill=glow)
        x, y = sx + 3, sy - (1 if f in (2, 3, 4) else 3)                       # settles on his hat
        d.point([(x - 1, y), (x + 1, y), (x, y - 1)], fill=dim)
        d.point((x, y), fill=glow)
        out.append(img)
    return out


GHOST = """
.WWW.
WKWKW
WWWWW
WWWWW
W.W.W
"""


def frames_ghost():
    """Evening: a ghost story for the crab, who wishes he hadn't."""
    out = []
    sx, sy = bx(53), FEET_Y - 9
    for f in range(GROUP):
        img = box_img()
        d = ImageDraw.Draw(img)
        draw_fire(d, f)
        boo = f in (3, 4)
        spr = WAVE_A if boo else SIT
        blit(img, spr, sx, stand_y(spr) if boo else sy)
        if f < 3:                                     # "and then, out of the mist..."
            white = (255, 255, 255)
            x0, y0 = sx + 8, sy - 13
            d.rectangle([x0, y0, x0 + 10, y0 + 8], fill=white)
            d.polygon([(x0 + 1, y0 + 8), (x0 + 4, y0 + 8), (x0 - 1, y0 + 11)], fill=white)
            sprite(d, GHOST, x0 + 3, y0 + 1 + f % 2, {"W": (92, 104, 156), "K": white})
        cx, cy = bx(78), FEET_Y - 2
        if boo:                                       # BOO!
            cy -= 6 if f == 3 else 3
            blit(img, BANG, cx + 8, cy - 3)
        elif f == 5:
            cx += 3
        sprite(d, CRAB_A if f % 2 or boo else CRAB_B, cx, cy, CRAB_COLORS)
        out.append(img)
    return out


# ---------------------------------------------------------------- the raft
# Moored off the beach, left of the palm. It grows with the day of the month and never plays,
# so it costs the TV nothing to animate.
RAFT_DAYS = (1, 4, 8, 12, 15, 21, 26, 30)       # the day each of raft_frames() first shows


def raft_frames():
    """The month's work, one full-scene picture a stage: loose logs, a deck, a mast by the 15th
    and a sail by the 28th. On the 30th it sinks, and on the 1st he starts again."""
    out = []
    bark, light, end, rope = (139, 90, 43), (172, 118, 62), (214, 172, 112), (216, 196, 136)
    dark, canvas, seam, patch = (96, 60, 28), (246, 236, 206), (212, 196, 156), (214, 84, 62)
    x0, x1, deck = 6, 27, 89                     # the deck's ends and its top row
    mast = 16

    def log(d, x, y, w):
        d.line([(x, y), (x + w, y)], fill=light)
        d.line([(x, y + 1), (x + w, y + 1)], fill=bark)
        d.line([(x + w, y), (x + w, y + 1)], fill=end)

    def wash(d, x, y, w):
        d.line([(x - 2, y), (x + w + 2, y)], fill=DROP)

    for stage in range(len(RAFT_DAYS)):
        img = Image.new("RGBA", (120, 120))
        d = ImageDraw.Draw(img)
        if stage == 7:                           # glug: the mast going down, a log and bubbles
            d.line([(mast + 1, 90), (mast + 6, 78)], fill=dark, width=1)
            d.polygon([(mast + 6, 79), (mast + 12, 87), (mast + 3, 88)], fill=canvas)
            d.line([(mast + 6, 79), (mast + 12, 87)], fill=seam)
            d.rectangle([mast + 6, 84, mast + 7, 85], fill=patch)
            wash(d, mast, 90, 11)
            log(d, 5, 91, 7)
            wash(d, 5, 93, 7)
            d.point([(mast - 2, 87), (mast - 3, 84), (mast - 1, 82), (mast + 14, 86)], fill=DROP)
            out.append(img)
            continue
        if stage == 0:                           # two logs that have not met
            log(d, x0, deck + 1, 11)
            wash(d, x0, deck + 3, 11)
            log(d, x0 + 6, deck + 5, 12)
            wash(d, x0 + 6, deck + 7, 12)
            out.append(img)
            continue
        logs = {1: 2, 2: 3}.get(stage, 3)
        for k in range(logs):
            y = deck + (3 - logs) * 2 + k * 2
            log(d, x0 + 2 - k * 2, y, x1 - x0 - (5 if stage == 1 else 0))          # skewed: seen from above
        wash(d, x0 - 2, deck + 6, x1 - x0 - (5 if stage == 1 else 0))
        if stage >= 2:                           # lashings
            for x in (x0 + 5, x1 - 3):
                d.line([(x, deck), (x - 4, deck + 5)], fill=rope)
        if stage >= 3:                           # a mooring line, and a barrel for the journey
            d.line([(x1 + 2, deck + 1), (x1 + 5, deck + 3)], fill=rope)
            d.line([(x1 + 5, deck + 3), (x1 + 9, deck + 2)], fill=rope)
            d.rectangle([x1 - 3, deck - 4, x1, deck], fill=(206, 146, 84))
            for y in (deck - 3, deck - 1):
                d.line([(x1 - 3, y), (x1, y)], fill=(104, 108, 120))
        if stage >= 4:
            d.line([(mast, deck - 18), (mast, deck + 1)], fill=dark)
            d.line([(mast + 1, deck - 17), (mast + 1, deck + 1)], fill=bark)
        if stage >= 5:                           # a boom, a yard and a steering oar
            d.line([(mast - 7, deck - 4), (mast + 5, deck - 4)], fill=bark)
            d.line([(mast - 5, deck - 16), (mast + 5, deck - 16)], fill=bark)
            d.line([(x0 - 4, deck + 5), (x0 + 3, deck - 2)], fill=light)
        if stage >= 6:                           # a much-mended sail and a flag
            d.polygon([(mast - 4, deck - 15), (mast + 4, deck - 15), (mast + 5, deck - 5), (mast - 7, deck - 5)],
                      fill=canvas)
            d.line([(mast - 5, deck - 10), (mast + 4, deck - 10)], fill=seam)
            d.rectangle([mast - 3, deck - 9, mast - 1, deck - 7], fill=patch)
            d.rectangle([mast + 1, deck - 13, mast + 2, deck - 12], fill=(90, 150, 200))
            d.line([(mast + 1, deck - 18), (mast + 4, deck - 18)], fill=patch)
            d.line([(mast + 1, deck - 17), (mast + 3, deck - 17)], fill=patch)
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


def pirate_ship():
    """Easter egg: on 19 September (Talk Like a Pirate Day) this sails in front of the ship, so it
    must cover every pixel of it: ship() lines up with the last ten rows."""
    img = Image.new("RGBA", (18, 18))
    d = ImageDraw.Draw(img)
    hull, trim, black, bone = (84, 52, 30), (196, 150, 60), (28, 26, 34), (240, 240, 232)
    d.line([(8, 0), (8, 11)], fill=(120, 84, 48))
    d.rectangle([3, 3, 13, 10], fill=black)                             # the sail
    d.rectangle([7, 4, 9, 6], fill=bone)                                # its skull
    d.point([(7, 5), (9, 5)], fill=black)
    d.point([(5, 7), (6, 8), (8, 8), (10, 8), (11, 7), (5, 9), (11, 9)], fill=bone)
    d.line([(9, 0), (11, 0)], fill=(200, 40, 40))                       # pennant
    d.line([(9, 1), (10, 1)], fill=(200, 40, 40))
    d.rectangle([0, 9, 2, 13], fill=hull)                               # stern castle
    d.rectangle([2, 11, 15, 13], fill=hull)
    d.line([(16, 12), (17, 11)], fill=hull)                             # bowsprit
    d.polygon([(0, 14), (17, 14), (15, 17), (2, 17)], fill=hull)
    d.line([(0, 14), (17, 14)], fill=trim)
    d.point([(5, 16), (8, 16), (11, 16)], fill=black)                   # gun ports
    return img


def whale_frames():
    """Easter egg: for the minute from 3:33 PM a whale comes up, blows, and waves its tail."""
    out = []
    skin, belly, spray = (74, 92, 122), (170, 186, 204), (226, 244, 255)
    for f in range(4):
        img = Image.new("RGBA", (20, 14))
        d = ImageDraw.Draw(img)
        if f < 3:                                                       # its back, head to the left
            d.chord([1, 7, 17, 19], 180, 360, fill=skin)
            d.rectangle([0, 13, 19, 13], fill=(0, 0, 0, 0))
            d.line([(2, 12), (7, 12)], fill=belly)
            d.point((4, 10), fill=(20, 24, 36))
            if f:
                d.line([(6, 7 - f * 2), (6, 6)], fill=spray)
                d.point([(5, 7 - f * 2), (7, 7 - f * 2), (4, 8 - f * 2), (8, 8 - f * 2)], fill=spray)
            if f == 2:
                d.point([(3, 6), (9, 6), (6, 1)], fill=spray)
        else:                                                           # and down it goes
            d.rectangle([10, 6, 12, 12], fill=skin)
            d.polygon([(11, 7), (6, 2), (6, 4), (10, 8)], fill=skin)
            d.polygon([(11, 7), (16, 2), (16, 4), (12, 8)], fill=skin)
        d.line([(0, 13), (19, 13)], fill=spray)
        out.append(img)
    return out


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


# Rain and snow fall only in the sky band, from under the date line to the horizon. Every
# frame repaints the layer's whole rectangle through all the layers under it, and the TV
# draws a full-width curtain down to the bottom of the screen visibly slowly.
PRECIP_Y = 40                       # half-res top of the band (screen y 80)
PRECIP_H = HORIZON + 6 - PRECIP_Y   # a little past the horizon (screen 60 px tall)
PRECIP_FADE = 8                     # rows at the bottom over which flakes and drops fade out
# Tuned on a TV: slow enough that it has time to spare between redraws. When it is always busy,
# the rain waits its turn and falls in uneven steps. Rain and castaway share a rate, so one
# redraw does for both.
CASTAWAY_FPS = 3
LATE_FPS = 1                        # his, while there are fireworks: the TV cannot draw both quickly
FIREWORKS_FPS = 3
FOAM_FPS = 1
PRECIP_FPS = 3
SNOW_FRAMES = 10                    # PRECIP_H / 10 = 3 half-res pixels a frame
RAIN_FRAMES = 3                     # PRECIP_H / 3 = 10 half-res pixels a frame


def fade_out(img):
    """Fade the bottom PRECIP_FADE rows to transparent, so snow and rain melt into the sea
    instead of stopping at the edge of their band."""
    px = img.load()
    for y in range(img.height - PRECIP_FADE, img.height):
        k = (img.height - y) / (PRECIP_FADE + 1)
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (r, g, b, round(a * k))
    return img


def rain_frames():
    """Frames that loop seamlessly: each drop falls a third of the band per frame."""
    out = []
    rnd = random.Random(3)
    drops = [(rnd.randrange(0, 120), rnd.randrange(0, PRECIP_H)) for _ in range(27)]
    for f in range(RAIN_FRAMES):
        img = Image.new("RGBA", (120, PRECIP_H))
        d = ImageDraw.Draw(img)
        for (x, y) in drops:
            yy = (y + f * PRECIP_H // RAIN_FRAMES) % PRECIP_H
            xx = (x - yy * 3 // 10) % 120    # slant follows the height, so both wrap together
            d.line([(xx, yy), (xx - 1, yy + 3)], fill=(170, 200, 240))
        out.append(fade_out(img))
    return out


def snow_frames():
    """Frames that loop seamlessly, at the rain's frame rate. Flakes, big and small, fall
    3 half-res pixels a frame and sway: single pixels taking bigger, fewer steps read as
    twinkling stars, not snow."""
    out = []
    rnd = random.Random(5)
    flakes = [(rnd.randrange(0, 120), rnd.randrange(0, PRECIP_H), rnd.random() < 0.4, rnd.random() * 2 * math.pi)
              for _ in range(30)]
    for f in range(SNOW_FRAMES):
        img = Image.new("RGBA", (120, PRECIP_H))
        d = ImageDraw.Draw(img)
        for (x, y, big, phase) in flakes:
            yy = (y + f * PRECIP_H // SNOW_FRAMES) % PRECIP_H
            xx = (x + round(math.sin(phase + f * 2 * math.pi / SNOW_FRAMES))) % 120
            if big:
                d.rectangle([xx, yy, xx + 1, yy + 1], fill=(255, 255, 255))
            else:
                d.point((xx, yy), fill=(236, 242, 252))
        out.append(fade_out(img))
    return out


WIND_Y, WIND_H = 42, 18             # half-res band of sky the gusts blow through (screen y 84-120)
WIND_FRAMES = 6
WIND_KMH = 30                       # a fresh breeze (Beaufort 5) or more


def wind_frames():
    """Cartoon gusts: streaks that whoosh in, stretch, curl and fade, taking turns, and a
    leaf tumbling across. Each streak has a blue edge under it, so it shows on pale sky,
    white cloud and grey alike. Loops seamlessly."""
    out = []
    gusts = [(6, 5, 0), (40, 12, 2), (76, 4, 4), (98, 13, 1)]   # (x, y, phase) in the band

    def streak(d, x0, x1, y, curl, a):
        d.line([(x0, y + 1), (x1, y + 1)], fill=(96, 140, 196, a))      # edge
        d.line([(x0, y), (x1, y)], fill=(250, 252, 255, a))
        if curl:                                                          # curls up and over
            pts = [(x1 + 1, y - 1), (x1 + 2, y - 2), (x1 + 2, y - 3), (x1 + 1, y - 4), (x1, y - 3)]
            d.point([(x + 1, y + 1) for (x, y) in pts], fill=(96, 140, 196, a))
            d.point(pts, fill=(250, 252, 255, a))

    for f in range(WIND_FRAMES):
        img = Image.new("RGBA", (120, WIND_H))
        d = ImageDraw.Draw(img)
        for (x, y, phase) in gusts:
            age = (f - phase) % WIND_FRAMES
            if age == 0:
                streak(d, x, x + 5, y, False, 200)
            elif age == 1:
                streak(d, x, x + 13, y, False, 255)
            elif age == 2:
                streak(d, x + 4, x + 16, y, True, 255)
            elif age == 3:
                streak(d, x + 11, x + 18, y, True, 150)
        # a leaf blown across, turning over as it goes
        lx = (f * 120 // WIND_FRAMES + 10) % 120
        ly = 8 + [0, -2, -1, 1, 0, -1][f]
        leaf, vein = (70, 165, 60, 255), (34, 100, 40, 255)
        if f % 2:
            d.point([(lx, ly), (lx + 1, ly), (lx + 2, ly), (lx + 1, ly + 1), (lx + 2, ly + 1), (lx + 3, ly + 1)], fill=leaf)
            d.point([(lx + 1, ly), (lx + 2, ly + 1)], fill=vein)
        else:
            d.point([(lx + 1, ly - 1), (lx, ly), (lx + 1, ly), (lx + 2, ly), (lx + 1, ly + 1), (lx + 1, ly + 2)], fill=leaf)
            d.point([(lx + 1, ly), (lx + 1, ly + 1)], fill=vein)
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



STALE_MIN = 35                      # minutes without fresh weather: two fetches in a row missed


def offline_icon():
    """Wi-Fi waves struck through, with a dark edge so it shows on any sky."""
    waves = """
...XXXXX...
.XX.....XX.
X..XXXXX..X
..X.....X..
....XXX....
...........
.....X.....
"""
    img = Image.new("RGBA", (13, 10))
    d = ImageDraw.Draw(img)
    white, red, edge = (255, 251, 232), (240, 70, 60), (11, 20, 32)
    dots = [(x + 1, y + 1, white) for y, row in enumerate(grid(waves)) for x, ch in enumerate(row) if ch == "X"]
    dots += [(x + 2, y, red) for y, x in enumerate(range(8, -1, -1))]
    for (x, y, _) in dots:
        d.point((x, y + 1), fill=edge)
    for (x, y, col) in dots:
        d.point((x, y), fill=col)
    return img


# ---------------------------------------------------------------- date easter eggs
# Full-scene overlays (120x120 half-res, transparent), drawn in scene coordinates.

def scene():
    return Image.new("RGBA", (120, 120))


def trunk_points():
    x0, y0 = TRUNK_BASE
    x1, y1 = CROWN
    pts = []
    for i in range(0, 21):
        t = i / 20
        pts.append((round(x0 + (x1 - x0) * t + math.sin(t * math.pi) * -3), round(y0 + (y1 - y0) * t)))
    return pts


def sun_image():
    img = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(img)
    d.ellipse([1, 1, 31, 31], fill=(255, 233, 160))
    d.ellipse([5, 5, 27, 27], fill=(255, 210, 63))
    return img


def frames_christmas():
    """Snow on the island and the palm, a snowman, a present and twinkling lights."""
    out = []
    snow = (240, 245, 255)
    bulbs = [(230, 50, 50), (60, 200, 90), (255, 210, 60), (80, 150, 255)]
    pts = trunk_points()
    cx, cy = CROWN
    fronds = [(-16, 6), (-12, -4), (-4, -9), (6, -8), (14, -2), (17, 7), (-18, 13), (10, 12)]
    for f in range(2):
        img = scene()
        d = ImageDraw.Draw(img)
        # snow lying on the island top
        d.ellipse([37, 85, 83, 91], fill=snow)
        d.ellipse([40, 84, 78, 88], fill=(255, 255, 255))
        # snow along the top of each frond
        for (dx, dy) in fronds:
            for k in range(3, 10):
                t = k / 10
                x = cx + dx * t
                y = cy + dy * t - 4 * math.sin(t * math.pi) * 0.5 - 1
                d.point((round(x), round(y)), fill=snow)
        # fairy lights wound round the trunk
        for i, (x, y) in enumerate(pts[1:16]):
            if i % 2 == 0:
                d.point((x + (1 if i % 4 == 0 else -1), y), fill=bulbs[(i // 2 + f) % 4])
        # present by the trunk
        d.rectangle([37, 82, 41, 86], fill=(200, 40, 50))
        d.line([(39, 82), (39, 86)], fill=(255, 215, 80))
        d.line([(37, 84), (41, 84)], fill=(255, 215, 80))
        d.point([(38, 81), (40, 81)], fill=(255, 215, 80))
        # snowman on the right of the island
        d.ellipse([77, 80, 83, 86], fill=(255, 255, 255))
        d.ellipse([78, 76, 82, 80], fill=(255, 255, 255))
        d.rectangle([78, 75, 82, 75], fill=(30, 30, 30))
        d.rectangle([79, 72, 81, 74], fill=(30, 30, 30))
        d.point([(79, 77), (81, 77)], fill=(30, 30, 30))
        d.point((82, 78), fill=(255, 140, 40))
        d.point([(80, 82), (80, 84)], fill=(30, 30, 30))
        out.append(img)
    return out


def frames_halloween():
    """A flickering jack-o'-lantern and bats flapping across the sky."""
    out = []
    bats = [(20, 42), (70, 50), (105, 40)]
    for f in range(6):
        img = scene()
        d = ImageDraw.Draw(img)
        # pumpkin, left of the trunk
        d.ellipse([35, 81, 42, 87], fill=(235, 120, 20))
        d.line([(38, 81), (38, 86)], fill=(200, 96, 16))
        d.rectangle([38, 79, 39, 80], fill=(60, 140, 50))
        glow = (255, 230, 90) if f % 3 else (255, 170, 40)
        d.point([(37, 83), (40, 83)], fill=glow)             # eyes
        d.line([(37, 85), (40, 85)], fill=glow)              # grin
        d.point((38, 86), fill=glow)
        # bats
        up_ = ["X.....X", ".XX.XX.", "...X..."]
        down = ["...X...", ".XX.XX.", "X.....X"]
        for k, (bx0, by0) in enumerate(bats):
            x = (bx0 - f * 5 - k * 3) % 134 - 8
            y = by0 + (1 if (f + k) % 2 else 0)
            spr = up_ if (f + k) % 2 else down
            for j, row in enumerate(spr):
                for i, ch in enumerate(row):
                    if ch == "X":
                        d.point((x + i, y + j), fill=(34, 16, 40))
        out.append(img)
    return out


HEART = """
.X.X.
XXXXX
.XXX.
..X..
"""


def heart(d, x, y, col):
    for j, row in enumerate(grid(HEART)):
        for i, ch in enumerate(row):
            if ch == "X":
                d.point((x + i, y + j), fill=col)


def frames_valentine():
    """A heart drawn in the sand and hearts floating up from the island."""
    out = []
    for f in range(6):
        img = scene()
        d = ImageDraw.Draw(img)
        heart(d, 63, 91, (214, 70, 96))
        for k in range(3):
            phase = (f + k * 2) % 6
            x = 56 + k * 6 + (1 if phase % 2 else 0)
            y = 78 - phase * 5
            col = [(255, 90, 130), (255, 130, 170), (240, 60, 100)][k]
            heart(d, x, y, col)
        out.append(img)
    return out


def frames_fireworks():
    """Three rockets that climb, burst and fade in the open sky, taking turns.

    Kept right of the palm, below the text and above the castaway's box: rectangles that touch
    are redrawn as one, and then the TV drops most of the frames, the climb first."""
    out = []
    bursts = [((68, 48), (255, 90, 160), 0), ((108, 48), (255, 210, 70), 3), ((88, 48), (90, 230, 140), 6)]
    top, bottom = 40, BOX[1] - 1
    for f in range(8):
        img = scene()
        d = ImageDraw.Draw(img)
        for (bx0, by0), col, start in bursts:
            age = (f - start) % 8
            if age < 3:                                   # climbing, on a tail of sparks
                y = bottom - 3 - age * 3
                d.line([(bx0, y), (bx0, min(bottom, y + 3))], fill=(255, 190, 90))
                d.line([(bx0, y - 1), (bx0, y)], fill=(255, 255, 235))
            elif age < 7:
                r = (3, 5, 7, 8)[age - 3]
                fade = col if age < 6 else tuple(c // 2 for c in col)
                for k in range(12):
                    a = k * math.pi / 6
                    x, y = math.cos(a), math.sin(a)
                    d.line([(bx0 + round(x * (r - 2)), by0 + round(y * (r - 2))),
                            (bx0 + round(x * r), by0 + round(y * r))], fill=fade)
                    if age in (4, 5):
                        d.point((bx0 + round(x * (r - 4)), by0 + round(y * (r - 4))), fill=(255, 255, 255))
                if age == 3:
                    d.rectangle([bx0 - 1, by0 - 1, bx0 + 1, by0 + 1], fill=(255, 255, 255))
        assert img.getbbox()[1] >= top and img.getbbox()[3] <= bottom + 1
        out.append(img)
    return out


SHAMROCK = """
..XXX..
..XXX..
XX.X.XX
XXXXXXX
XX.X.XX
...X...
....X..
"""


def sprite(d, txt, x, y, colors):
    """Draw a small grid sprite; colors maps each character to a colour."""
    for j, row in enumerate(grid(txt)):
        for i, ch in enumerate(row):
            if ch in colors:
                d.point((x + i, y + j), fill=colors[ch])


def frames_stpatricks():
    """A rainbow ending in a pot of gold on the island, and shamrocks drifting by."""
    out = []
    bands = [(230, 60, 60), (245, 150, 50), (250, 220, 70), (70, 190, 90), (70, 130, 230), (150, 90, 200)]
    leaves = [((8, 44), (60, 180, 80)), ((52, 52), (40, 150, 60)), ((92, 42), (80, 200, 100))]
    for f in range(6):
        img = scene()
        d = ImageDraw.Draw(img)
        # rainbow from the pot, arcing out over the sea
        for k, col in enumerate(bands):
            r = 17 - k
            d.arc([97 - r, 83 - r, 97 + r, 83 + r], 180, 360, fill=col)
        # pot of gold
        d.rectangle([77, 83, 83, 87], fill=(34, 34, 40))
        d.line([(76, 83), (84, 83)], fill=(60, 60, 70))
        d.ellipse([77, 80, 83, 84], fill=(240, 196, 50))
        d.point((79 + f % 3, 81), fill=(255, 250, 200))           # glint
        # shamrocks drifting right and bobbing
        for k, ((x0, y0), col) in enumerate(leaves):
            x = (x0 + f * 4 + k * 5) % 128 - 8
            y = y0 + (1 if (f + k) % 3 == 0 else 0)
            sprite(d, SHAMROCK, x, y, {"X": col})
        out.append(img)
    return out


EGG = """
.A.
AAA
BBB
AAA
.A.
"""

CHICK = """
.YY..
YYEYO
YYYY.
.YY..
.O.O.
"""


def frames_easter():
    """Painted eggs hidden round the island and a chick hopping about."""
    out = []
    eggs = [((35, 82), (240, 140, 180), (255, 240, 120)), ((44, 87), (140, 200, 250), (255, 255, 255)),
            ((70, 86), (180, 140, 240), (255, 200, 90)), ((81, 82), (150, 220, 140), (240, 110, 150))]
    hop = [0, 1, 2, 1, 0, 0]
    for f in range(6):
        img = scene()
        d = ImageDraw.Draw(img)
        for (x, y), a, b in eggs:
            sprite(d, EGG, x, y, {"A": a, "B": b})
        x = 74 + [0, 1, 2, 3, 3, 3][f]
        sprite(d, CHICK, x, 82 - hop[f], {"Y": (255, 222, 60), "E": (30, 20, 12), "O": (245, 140, 40)})
        out.append(img)
    return out


LANTERN = """
.GGG.
RRRRR
RRrRR
RRrRR
RRRRR
.GGG.
..G..
..g..
"""


def frames_lunar():
    """Red lanterns swaying from the palm and a string of firecrackers popping on the sand."""
    out = []
    cx, cy = CROWN
    hooks = [(cx - 12, cy + 3), (cx + 12, cy + 3)]     # under the left and right fronds
    sway = [0, 1, 0, -1]
    for f in range(4):
        img = scene()
        d = ImageDraw.Draw(img)
        for k, (hx, hy) in enumerate(hooks):
            s = sway[(f + k) % 4]
            d.line([(hx, hy), (hx + s, hy + 2)], fill=(200, 160, 60))
            sprite(d, LANTERN, hx + s - 2, hy + 3, {"R": (220, 36, 36), "r": (255, 120, 70),
                                                     "G": (240, 190, 60), "g": (200, 40, 40)})
        # firecrackers left of the trunk (clear of his campfire), a different one popping each frame
        for i in range(5):
            x, y = 38 + i * 2, 89 - (i % 2)
            d.line([(x, y), (x, y + 1)], fill=(210, 30, 30))
            if i == (f * 2) % 5:
                d.point([(x, y - 2), (x - 1, y - 1), (x + 1, y - 1)], fill=(255, 230, 90))
                d.point((x, y - 3), fill=(255, 255, 255))
        out.append(img)
    return out


def frames_july4():
    """A flag on the island, waving."""
    out = []
    red, white, blue = (210, 40, 50), (245, 245, 245), (40, 60, 150)
    for f in range(4):
        img = scene()
        d = ImageDraw.Draw(img)
        d.line([(82, 70), (82, 87)], fill=(120, 90, 60))      # pole
        d.point((82, 69), fill=(240, 200, 70))
        for i in range(10):
            dy = round(math.sin((i - f * 2) * 0.8) * 0.9) if i else 0
            for j in range(6):
                col = blue if (i < 4 and j < 3) else (red if j % 2 == 0 else white)
                if i < 4 and j < 3 and (i + j) % 2 == 1:
                    col = white                                  # stars
                d.point((83 + i, 70 + j + dy), fill=col)
        out.append(img)
    return out


def draw_bunting(d, colors):
    """Little flags on a string from the palm trunk to a pole on the right of the island."""
    x0, x1, y0 = 43, 84, 64
    d.line([(x1, y0 - 1), (x1, 87)], fill=(120, 90, 60))
    for x in range(x0, x1):
        t = (x - x0) / (x1 - x0)
        y = y0 + round(math.sin(t * math.pi) * 4)
        d.point((x, y), fill=(245, 240, 225))
        k, i = divmod(x - x0 - 1, 5)
        if x > x0 and i < 3 and k < 8:
            d.line([(x, y + 1), (x, y + (3 if i == 1 else 1))], fill=colors[k % len(colors)])


def frames_birthday():
    """A cake with flickering candles, balloons bobbing over it, bunting and a present."""
    out = []
    pink, cream, sponge = (255, 120, 170), (255, 246, 226), (190, 120, 66)
    balloons = [(23, 67, (235, 60, 70)), (28, 62, (70, 140, 245)), (33, 68, (255, 205, 60))]
    for f in range(4):
        img = scene()
        d = ImageDraw.Draw(img)
        draw_bunting(d, [(235, 60, 70), (255, 205, 60), (70, 190, 100), (70, 140, 245)])
        # balloons on strings held down by the cake, left of the trunk and of his box
        for k, (x, y, col) in enumerate(balloons):
            y += [0, 1, 1, 0][(f + k) % 4]
            d.line([(x, y + 4), (36, 85)], fill=(225, 225, 230))
            d.ellipse([x - 2, y - 3, x + 2, y + 2], fill=col)
            d.point((x, y + 3), fill=col)
            d.point((x - 1, y - 2), fill=(255, 255, 255))
        # cake: two tiers, icing, three candles
        d.rectangle([35, 87, 43, 90], fill=sponge)
        d.line([(35, 87), (43, 87)], fill=pink)
        d.point([(36, 88), (39, 88), (42, 88)], fill=pink)
        d.rectangle([36, 84, 42, 86], fill=cream)
        d.line([(36, 84), (42, 84)], fill=pink)
        for k, x in enumerate((37, 39, 41)):
            d.line([(x, 82), (x, 83)], fill=[(120, 200, 255), (255, 255, 255), (150, 230, 140)][k])
            d.point((x, 81), fill=(255, 220, 80) if (f + k) % 2 else (255, 150, 40))
        # present
        d.rectangle([76, 82, 81, 86], fill=(120, 80, 210))
        d.line([(78, 82), (78, 86)], fill=(255, 215, 80))
        d.line([(76, 84), (81, 84)], fill=(255, 215, 80))
        d.point([(77, 81), (79, 81)], fill=(255, 215, 80))
        out.append(img)
    return out


def frames_anniversary():
    """For any anniversary: champagne on ice with the cork popping, two glasses, gold bunting."""
    out = []
    gold, pale = (240, 196, 70), (255, 244, 190)
    fizz = [[], [(39, 75), (38, 73), (40, 73)], [(36, 73), (42, 73), (39, 71), (38, 75)],
            [(34, 75), (43, 75), (37, 72), (41, 71)], [(34, 78), (43, 78), (39, 74)], []]
    cork = [(39, 76), (38, 71), (35, 68), (32, 67), (30, 70), None]
    for f in range(6):
        img = scene()
        d = ImageDraw.Draw(img)
        draw_bunting(d, [gold, (250, 250, 245)])
        # bottle in an ice bucket, left of the trunk
        d.rectangle([38, 80, 40, 85], fill=(36, 110, 66))
        d.line([(39, 77), (39, 79)], fill=gold)
        d.line([(38, 82), (40, 82)], fill=pale)
        d.rectangle([36, 85, 42, 90], fill=(176, 186, 200))
        d.line([(36, 85), (42, 85)], fill=(226, 234, 244))
        d.line([(37, 87), (37, 89)], fill=(226, 234, 244))
        d.point([(36, 84), (37, 83), (41, 84), (42, 84)], fill=(200, 236, 255))
        if cork[f]:
            d.point([cork[f], (cork[f][0], cork[f][1] - 1)], fill=(190, 140, 80))
        d.point(fizz[f], fill=pale)
        # two glasses on the right
        for x in (76, 80):
            d.rectangle([x, 80, x + 2, 82], fill=gold)
            d.line([(x, 79), (x + 2, 79)], fill=(255, 255, 255))
            d.line([(x + 1, 83), (x + 1, 85)], fill=(225, 235, 245))
            d.line([(x, 86), (x + 2, 86)], fill=(225, 235, 245))
        out.append(img)
    return out


def frames_newyear():
    """New Year: a mirror ball in the palm, a sparkler in the sand, bunting and confetti."""
    out = []
    pink, cyan, gold, silver = (250, 70, 160), (90, 220, 240), (255, 214, 90), (226, 232, 244)
    for f in range(4):
        img = scene()
        d = ImageDraw.Draw(img)
        draw_bunting(d, [pink, silver, cyan, gold])
        # confetti on the sand
        for k, (x, y) in enumerate([(49, 89), (56, 96), (62, 88), (67, 96), (71, 92), (76, 90), (43, 93), (74, 95)]):
            d.point((x, y), fill=[pink, cyan, gold][k % 3])
        # mirror ball, hung from the left frond, and the lights it throws
        bx0, by0 = 18, 64
        d.line([(bx0, 60), (bx0, by0 - 3)], fill=silver)
        d.ellipse([bx0 - 3, by0 - 3, bx0 + 3, by0 + 3], fill=(150, 162, 186))
        for y in range(-2, 3):
            for x in range(-2, 3):
                if (x + y * 2 + f) % 4 == 0:
                    d.point((bx0 + x, by0 + y), fill=(255, 255, 255))
                elif (x + y * 2 + f) % 4 == 2:
                    d.point((bx0 + x, by0 + y), fill=[pink, cyan, gold][(x + y) % 3])
        for k, (x, y) in enumerate([(-7, -2), (7, -1), (-6, 4), (7, 4)]):
            if (k + f) % 2:
                d.point((bx0 + x, by0 + y), fill=[pink, cyan, gold, silver][(k + f) % 4])
        # a big sparkler, left of his box: right behind him it would be redrawn with him
        x, y = 38, 80
        d.line([(x, y), (x, 88)], fill=(130, 130, 140))
        burst = [[(-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2)], [(-2, -1), (2, -1), (-1, 2), (1, 2), (0, -4)],
                 [(-4, 0), (4, 0), (-1, -3), (1, -3), (2, -2), (-2, 2)], [(-3, -2), (3, -2), (-3, 2), (3, 2), (0, -2)]][f]
        d.point([(x + a, y + b) for a, b in burst], fill=gold)
        d.point([(x, y), (x - 1, y), (x + 1, y), (x, y - 1)], fill=(255, 255, 255))
        out.append(img)
    return out


def shark_fin():
    img = Image.new("RGBA", (10, 7))
    d = ImageDraw.Draw(img)
    d.polygon([(2, 5), (6, 0), (7, 5)], fill=(96, 108, 120))
    d.line([(6, 0), (7, 5)], fill=(150, 162, 174))
    d.line([(0, 6), (9, 6)], fill=(220, 240, 255))
    return img


# ---------------------------------------------------------------- theme.json
def scr(v):
    return v * S


def split_overlay(frames, gap=4):
    """Split full-scene overlay frames into what never changes and what does.

    Each changed frame of an animation repaints its whole rectangle through every layer
    under it, which the TV does visibly slowly for big rectangles. So the unchanging pixels
    become one static image (drawn once), and the changing ones become small animations,
    one per horizontal band of change (bands closer than `gap` rows merge).
    Returns (still, still_box, [(frames, box), ...]); boxes are half-res (x0, y0, x1, y1),
    still is None when nothing is static."""
    w, h = frames[0].size
    f0 = frames[0].tobytes()
    changed = [False] * h
    cols = [None] * h                       # per row: (min x, max x) of changed pixels
    datas = [f.tobytes() for f in frames[1:]]
    for y in range(h):
        row = slice(y * w * 4, (y + 1) * w * 4)
        xs = [x for x in range(w) if any(d[row][x * 4:x * 4 + 4] != f0[row][x * 4:x * 4 + 4] for d in datas)]
        if xs:
            changed[y], cols[y] = True, (min(xs), max(xs))
    bands, start, last = [], None, None
    for y in range(h):
        if changed[y]:
            if start is not None and y - last > gap:
                bands.append((start, last))
                start = None
            if start is None:
                start = y
            last = y
    if start is not None:
        bands.append((start, last))
    animated, still = [], frames[0].copy()
    for (y0, y1) in bands:
        x0 = min(cols[y][0] for y in range(y0, y1 + 1) if cols[y])
        x1 = max(cols[y][1] for y in range(y0, y1 + 1) if cols[y])
        box = (x0, y0, x1 + 1, y1 + 1)
        animated.append(([f.crop(box) for f in frames], box))
        still.paste((0, 0, 0, 0), box)      # the animation draws these pixels instead
    still_box = still.getbbox()
    return (still.crop(still_box) if still_box else None), still_box, animated


EDITIONS = {
    # name: (theme id, theme name, hat colour, hat band)
    None: ("island-time", "Island Time", (232, 192, 96), (176, 128, 56)),
    "christmas": ("island-time-christmas", "Island Time: Christmas", (210, 40, 40), (245, 245, 245)),
    "halloween": ("island-time-halloween", "Island Time: Halloween", (96, 48, 140), (245, 150, 40)),
    "valentine": ("island-time-valentine", "Island Time: Valentine", (240, 120, 170), (200, 40, 90)),
    "stpatricks": ("island-time-stpatricks", "Island Time: St Patrick's", (46, 150, 70), (240, 196, 50)),
    "easter": ("island-time-easter", "Island Time: Easter", (190, 160, 235), (255, 214, 90)),
    "lunar": ("island-time-lunar", "Island Time: Lunar New Year", (200, 30, 36), (240, 190, 60)),
    "july4": ("island-time-july4", "Island Time: Fourth of July", (40, 60, 150), (210, 40, 50)),
    "birthday": ("island-time-birthday", "Island Time: Birthday", (60, 196, 206), (240, 80, 150)),
    "anniversary": ("island-time-anniversary", "Island Time: Anniversary", (246, 240, 224), (214, 164, 48)),
    "newyear": ("island-time-newyear", "Island Time: New Year", (214, 222, 236), (230, 50, 150)),
}
# Each edition's always-on overlay animation: (frames function, fps)
EDITION_ART = {
    "christmas": (frames_christmas, 1),
    "halloween": (frames_halloween, 4),
    "valentine": (frames_valentine, 3),
    "stpatricks": (frames_stpatricks, 3),
    "easter": (frames_easter, 3),
    "lunar": (frames_lunar, 2),
    "july4": (frames_july4, 2),
    "birthday": (frames_birthday, 2),
    "anniversary": (frames_anniversary, 1),
    "newyear": (frames_newyear, 1),
}
# Variants of every edition. The theme format cannot read the TV's own unit or 12/24-hour
# setting, so each combination is its own package. Variants keep the edition's theme id, so
# installing one replaces another instead of piling up against the 16-package limit.
UNITS = ("c", "f")
CLOCKS = (12, 24)


def variant_name(theme_id, units, clock):
    """Folder (and .stheme file) name of one variant: island-time[-f][-24h]."""
    return theme_id + ("-f" if units == "f" else "") + ("-24h" if clock == 24 else "")
VERSION = "1.4.0"

# Activity groups in the "castaway" animation (GROUP frames each).
FISH, WALK, WAVE, BONK, STRETCH, BREAKFAST, TALLY, RAFT, CASTLE, JUGGLE, CAMPFIRE, ROAST, STARS = range(13)
LUNCH_FISH, LUNCH_NUT, CRAB, BOTTLE, UKULELE = range(13, 18)
SHAVE, JOG, WASH, SNORKEL, PELICAN, KITE, TURTLE, BOOT, PHONE, DANCE, FIREFLIES, GHOSTS = range(18, 30)
ACTIVITIES = {FISH: frames_fishing, WALK: frames_walk, WAVE: frames_wave, BONK: frames_coconut,
              STRETCH: frames_stretch, BREAKFAST: frames_breakfast, TALLY: frames_tally, RAFT: frames_raft,
              CASTLE: frames_sandcastle, JUGGLE: frames_juggle, CAMPFIRE: frames_campfire,
              ROAST: frames_roast, STARS: frames_stargaze, LUNCH_FISH: frames_lunch_fish,
              LUNCH_NUT: frames_lunch_coconut, CRAB: frames_crab, BOTTLE: frames_bottle, UKULELE: frames_ukulele,
              SHAVE: frames_shave, JOG: frames_jog, WASH: frames_wash, SNORKEL: frames_snorkel,
              PELICAN: frames_pelican, KITE: frames_kite, TURTLE: frames_turtle, BOOT: frames_boot,
              PHONE: frames_phone, DANCE: frames_dance, FIREFLIES: frames_fireflies, GHOSTS: frames_ghost}


# Only in the everyday theme: the editions have no files to spare for them.
KITE_LOST = len(ACTIVITIES)
EXTRA_ACTIVITIES = {KITE_LOST: frames_kite_lost}


def schedule(*pairs):
    return [{"at": at, "frame": g} for at, g in pairs]


# Each part of the day gets its own minute-by-minute schedule (at most 16 changes).
# Every one keeps the :30 ship and wave.
MORNING = schedule((0, STRETCH), (4, WASH), (10, SHAVE), (15, BREAKFAST), (21, TALLY), (26, JOG), (30, WAVE),
                   (31, FISH), (37, JOG), (41, JUGGLE), (46, SHAVE), (50, WASH), (55, WALK))
DAYTIME = schedule((0, FISH), (6, SNORKEL), (12, RAFT), (16, TURTLE), (20, BONK), (21, CASTLE), (26, CRAB),
                   (30, WAVE), (31, FISH), (36, PELICAN), (41, PHONE), (46, RAFT), (50, BONK), (51, KITE),
                   (56, WALK))
LUNCH = schedule((0, ROAST), (8, LUNCH_FISH), (17, WALK), (20, BONK), (21, LUNCH_NUT), (30, WAVE),
                 (31, FISH), (40, LUNCH_NUT), (50, BONK), (51, LUNCH_FISH), (57, WALK))   # from noon to 1 PM
WINDY = schedule((0, FISH), (6, KITE_LOST), (12, RAFT), (16, TURTLE), (20, BONK), (21, CASTLE), (26, CRAB),
                 (30, WAVE), (31, FISH), (36, PELICAN), (41, PHONE), (46, RAFT), (50, BONK), (51, KITE_LOST),
                 (56, WALK))                                 # DAYTIME when the wind is over WIND_KMH
AFTERNOON = schedule((0, CASTLE), (6, FISH), (10, BOOT), (15, BOTTLE), (20, BONK), (21, JUGGLE), (26, SNORKEL),
                     (30, WAVE), (31, FISH), (36, PELICAN), (41, RAFT), (46, TURTLE), (50, BONK), (51, PHONE),
                     (56, WALK))                                                       # from 3 to 5 PM
EVENING = schedule((0, CAMPFIRE), (5, ROAST), (12, DANCE), (18, UKULELE), (24, FIREFLIES), (30, WAVE),
                   (31, STARS), (37, GHOSTS), (43, UKULELE), (48, DANCE), (52, ROAST), (56, FIREFLIES))

# The New Year edition from 8 PM until 1 AM.
PARTY = schedule((0, DANCE), (6, LUNCH_NUT), (12, UKULELE), (18, DANCE), (24, CAMPFIRE), (30, WAVE),
                 (31, STARS), (37, DANCE), (43, LUNCH_NUT), (48, UKULELE), (54, DANCE))

# The demo plays every activity in two minutes, in the order of his day: 15 a minute for
# DEMO_SECONDS each. The ones by the fire come last, under a night sky.
DEMO_SECONDS = 4
DEMO = ((STRETCH, WASH, SHAVE, BREAKFAST, TALLY, JOG, FISH, SNORKEL, TURTLE, BONK, CASTLE, CRAB, WAVE, PELICAN, RAFT),
        (LUNCH_FISH, LUNCH_NUT, KITE, BOOT, BOTTLE, JUGGLE, PHONE, WALK,
         CAMPFIRE, ROAST, UKULELE, DANCE, STARS, GHOSTS, FIREFLIES))
DEMO_NIGHT = DEMO[1].index(CAMPFIRE) * DEMO_SECONDS      # the second of the second minute it gets dark


# Weather for test builds (--force-weather): (Open-Meteo weather code, wind in km/h).
FORCED_WEATHER = {
    "clear": (0, 0),
    "cloudy": (2, 0),
    "overcast": (3, 0),
    "fog": (45, 0),
    "rain": (61, 0),
    "snow": (73, 0),
    "wind": (2, 40),
    "storm": (95, 60),          # rain and wind
    "blizzard": (75, 60),       # snow and wind
}


def force_weather(layers, weather, dark_hours):
    """The layers with the weather decided now instead of by the feed: weather rules that hold
    are dropped, and so are layers whose rules do not. Day and night follow the clock, so a
    test build looks right on a TV that has not been allowed to fetch the weather."""
    code, wind = FORCED_WEATHER[weather]
    forced = {"wx.code": code, "wx.wind": wind}
    light_hours = [[h, h] for h in range(24) if not any(a <= h <= b for a, b in dark_hours)]
    light_hours = [[light_hours[0][0], light_hours[-1][1]]]
    out = []
    for layer in layers:
        show, visible = [], True
        for rule in layer.get("show", []):
            if rule["source"] in forced:
                visible &= any(a <= forced[rule["source"]] <= b for a, b in rule["in"])
            elif rule["source"] == "wx.day":
                if rule["in"] == [[1, 1]]:
                    show.append({**rule, "source": "time.hour", "in": light_hours})
                elif rule["in"] == [[0, 0]]:
                    show.append({"source": "time.hour", "in": dark_hours})
                else:                           # a "-fb" twin, for when there is no feed
                    visible = False
            else:
                show.append(rule)
        y = layer.get("bind", {}).get("y", {})
        if y.get("source") in forced:           # parked off-screen, or not, by the weather
            fair, bad = y["output"]
            y = bad if forced[y["source"]] >= y["input"][1] else fair
            visible &= 0 <= y < 240
            layer = {**layer, "y": y, "bind": {k: v for k, v in layer["bind"].items() if k != "y"}}
        if visible:
            layer = {k: v for k, v in layer.items() if k != "show"}
            out.append({**layer, "show": show} if show else layer)
    return out


def demo_layers(layers):
    """The everyday theme's layers rebuilt as a demo: every activity and every stage of the raft
    by the second instead of the hour and the day, and nothing that needs the weather."""
    by_id = {l["id"]: l for l in layers}

    def minute(n, **rule):
        return {"source": "time.minute", "every": 2, "in": [[n, n]], **rule}

    def when(id_, new_id, *show):
        return {**by_id[id_], "id": new_id, "show": list(show)}

    dusk = {"source": "time.second", "in": [[DEMO_NIGHT, 59]]}
    light = {"source": "time.second", "in": [[0, DEMO_NIGHT - 1]]}
    out = [when("sky-day", "sky-day", minute(0, missing=True)), when("sky-day", "sky-day-2", minute(1), light),
           when("sky-night", "sky-night", minute(1), dusk), when("moon", "moon", minute(1), dusk),
           when("palm-day", "palm-day", minute(0, missing=True)), when("palm-day", "palm-day-2", minute(1), light),
           when("palm-night", "palm-night", minute(1), dusk)]
    raft = {"source": "time.second", "stops": [{"at": k * 60 // len(RAFT_DAYS), "frame": k}
                                               for k in range(len(RAFT_DAYS))]}
    out += [{**by_id["raft"], "bind": {"frame": raft}}, by_id["foam"]]
    for n, acts in enumerate(DEMO):
        stops = schedule(*((k * DEMO_SECONDS, g) for k, g in enumerate(acts)))
        out.append({**by_id["daytime"], "id": f"scenes-{n + 1}", "show": [minute(n, missing=n == 0)],
                    "bind": {"frame": {"source": "time.second", "stops": stops, "group": GROUP}}})
    out += [l for l in layers if l["id"].removesuffix("-sh") in ("time", "ampm", "date")]
    for id_ in ("temp-sh", "temp"):
        out.append({**{k: v for k, v in by_id[id_].items() if k != "bind"}, "value": "DEMO"})
    return out


def build(edition=None, units="c", clock=12, dest=None, weather=None, demo=False):
    """Write one variant's theme.json and pictures to dest/<variant name>/ (default sources/)
    and return that folder. `weather` (a FORCED_WEATHER name) makes a test build that always
    shows that weather, with its own theme id so it installs beside the real theme. `demo` makes
    the everyday theme's demo (demo_layers()), which has its own id too."""
    theme_id, theme_name, hat, band = EDITIONS[edition]
    tags = (["F"] if units == "f" else []) + (["24h"] if clock == 24 else [])
    if weather:
        theme_id += "-test-" + weather
        tags.append("test: " + weather)
    if demo:
        theme_id, theme_name = theme_id + "-demo", theme_name + ": Demo"
    if tags:
        theme_name += " (" + ", ".join(tags) + ")"
    out = Path(dest or ROOT / "sources") / variant_name(theme_id, units, clock)
    if out.exists():
        shutil.rmtree(out)
    (out / "images").mkdir(parents=True)
    P["Y"], P["y"] = hat, band                      # the edition's hat

    # Every picture under a change costs the TV three storage reads a row, so the island is
    # part of the sky pictures. Only the palm's top, which the clouds, the ship and the gull
    # pass behind, is a layer of its own.
    # An edition's unchanging decorations are painted into them too, for the same reason.
    still, animated, still_scene = None, [], scene()
    if edition:
        art_fn, art_fps = EDITION_ART[edition]
        still, still_box, animated = split_overlay(art_fn())
        if still is not None:
            still_scene.paste(still, still_box[:2])
    palms = {}
    for night, name in ((False, "day"), (True, "night")):
        fg = foreground(night)
        palm = fg.crop((0, 0, 120, PALM_Y))
        palms[name] = palm.getbbox()
        palm.alpha_composite(still_scene.crop((0, 0, 120, PALM_Y)))        # what hangs on the palm itself
        save(palm.crop(palms[name]), out / f"images/palm-{name}.png")
        fg.paste((0, 0, 0, 0), (0, 0, 120, PALM_Y))
        for art, file in ((background(night), name), (overcast(night), "overcast-" + name)):
            art.alpha_composite(fg)
            art.alpha_composite(still_scene)
            pic = up(art)
            if file == "day":                       # the sun in it, too
                pic.alpha_composite(sun_image(), (196, 10))
            pic.save(out / f"images/{file}.png")
    save(ship(), out / "images/ship.png")
    save(cloud(), out / "images/cloud.png")
    save(cloud(dark=True), out / "images/cloud-dark.png")
    save(shark_fin(), out / "images/shark.png")
    save(offline_icon(), out / "images/offline.png")
    if edition is None:
        save(pirate_ship(), out / "images/pirates.png")

    def anim(name, frames, double=True):
        d = out / "animations" / name
        d.mkdir(parents=True, exist_ok=True)
        for i, fr in enumerate(frames):
            (up(fr) if double else fr).save(d / f"{i:03d}.png")
        f0 = up(frames[0]) if double else frames[0]
        return f0.size, len(frames)

    eggs = edition is None and not demo             # the everyday theme's surprises
    activities = {**ACTIVITIES, **(EXTRA_ACTIVITIES if eggs else {})}
    acts = [fr for g in range(len(activities)) for fr in activities[g]()]
    (cw, ch), n_acts = anim("castaway", acts)
    anim("sleep", frames_sleep())
    (gw, gh), _ = anim("gull", gull_frames())
    (rw, rh), _ = anim("rain", rain_frames())
    (ww, wh), _ = anim("wind", wind_frames())
    anim("snow", snow_frames())
    foam = foam_frames()                            # only the rows it uses: it must not touch his box
    foam_y = min(fr.getbbox()[1] for fr in foam)
    (fw, fh), _ = anim("foam", [fr.crop((0, foam_y, *fr.size)) for fr in foam])
    (mw, mh), _ = anim("moon", moon_frames(), double=False)
    if eggs:
        (whw, whh), n_whale = anim("whale", whale_frames())
    # Fireworks cropped to the sky the bursts use: a full-screen animation repaints the whole
    # screen every frame, which the TV draws visibly slowly.
    fw_frames = frames_fireworks()
    fw_box = fw_frames[0].getbbox()
    for fr in fw_frames[1:]:
        b = fr.getbbox()
        fw_box = (min(fw_box[0], b[0]), min(fw_box[1], b[1]), max(fw_box[2], b[2]), max(fw_box[3], b[3]))
    (fww, fwh), _ = anim("fireworks", [fr.crop(fw_box) for fr in fw_frames])
    fwx, fwy = scr(fw_box[0]), scr(fw_box[1])
    raft = raft_frames()                            # cropped to what any stage uses
    raft_box = [f(fr.getbbox()[i] for fr in raft) for i, f in enumerate((min, min, max, max))]
    (raw, rah), n_raft = anim("raft", [fr.crop(raft_box) for fr in raft])
    art_layers = []
    for k, (frames, box) in enumerate(animated):
        name = edition if k == 0 else f"{edition}-{k + 1}"
        (aw, ah), n = anim(name, frames)
        art_layers.append({"id": name, "type": "animation", "x": scr(box[0]), "y": scr(box[1]),
                           "width": aw, "height": ah, "source": "animations/" + name,
                           "frames": n, "fps": art_fps, "loop": True})

    party = edition == "newyear"
    fireworks = edition in ("july4", "anniversary", "newyear")           # from 8 PM
    LATE_H = [[0, 0], [20, 23]] if party else [[20, 21]]                 # he is up, and so are the fireworks
    NIGHT_H = [[1, 6]] if party else [[0, 6], [22, 23]]          # he sleeps 22:00-06:59
    DARK_FALLBACK = [[0, 6], [19, 23]]    # sky when there is no weather data
    missing_only = {"source": "wx.day", "in": [[-99, -98]], "missing": True}

    rain_codes = [[51, 67], [80, 82], [95, 99]]
    snow_codes = [[71, 77], [85, 86]]
    cloud_codes = [[1, 2]]                 # partly cloudy: a white cloud drifts by
    overcast_codes = [[3, 3], [45, 99]]    # overcast, fog, drizzle, rain, snow, storms
    clear_codes = [[0, 2]]                 # moon visible
    blue_codes = [[0, 2], [4, 44]]         # every code that is not overcast
    # Only the sky in view is shown: the TV reads every full-screen picture under
    # a change, even one that is completely covered, and each one slows every animation down.
    by_day = {"source": "wx.day", "in": [[1, 1]], "missing": True}
    by_night = {"source": "wx.day", "in": [[0, 0]]}
    shadow = "#0b1420"

    def when_overcast(y, otherwise):
        """A `y` binding that parks a layer off-screen by the weather, for no show rule.
        (Codes 0-2 are fair, 3 and up overcast or worse.)"""
        return {"source": "wx.code", "input": [2, 3], "output": [otherwise, y]}

    def in_hours(x0, y0, first, last):
        """The same for hours first..last of the day."""
        return {"x": {"source": "time.hour", "input": [first - 1, first], "output": [-240, x0]},
                "y": {"source": "time.hour", "input": [last, last + 1], "output": [y0, 479]}}

    def castaway(id_, hours, stops, missing=False, fps=CASTAWAY_FPS):
        rule = {"source": "time.hour", "in": hours}
        if missing:
            rule["missing"] = True
        return {"id": id_, "type": "animation", "x": scr(BOX[0]), "y": scr(BOX[1]), "width": cw,
                "height": ch, "source": "animations/castaway", "frames": n_acts, "fps": fps, "loop": True,
                "bind": {"frame": {"source": "time.minute", "stops": stops, "group": GROUP}},
                "show": [rule]}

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

    if edition == "christmas":
        # A white Christmas whatever the forecast says: the grey sky alone, not drawn over the
        # blue one, since every repaint reads every full-screen layer under it.
        layers = [{"id": "sky-day", "type": "image", "x": 0, "y": 0, "source": "images/overcast-day.png",
                   "show": [by_day]}]
    else:
        layers = [
            {"id": "sky-day", "type": "image", "x": 0, "y": 0, "source": "images/day.png",
             "show": [by_day, {"source": "wx.code", "in": blue_codes, "missing": True}]},
            {"id": "sky-overcast", "type": "image", "x": 0, "y": 0, "source": "images/overcast-day.png",
             "show": [by_day, {"source": "wx.code", "in": overcast_codes}]},
        ]
    layers += [
        # Night sky: from the weather feed's is_day, or by the clock when there is no data.
        {"id": "sky-night", "type": "image", "x": 0, "y": 0, "source": "images/night.png",
         "show": [by_night, {"source": "wx.code", "in": blue_codes, "missing": True}]},
        {"id": "sky-night-fb", "type": "image", "x": 0, "y": 0, "source": "images/night.png",
         "show": [missing_only, {"source": "time.hour", "in": DARK_FALLBACK}]},
        {"id": "sky-night-overcast", "type": "image", "x": 0, "y": 0, "source": "images/overcast-night.png",
         "show": [by_night, {"source": "wx.code", "in": overcast_codes}]},
        moon("moon", [by_night, {"source": "wx.code", "in": clear_codes}]),
        moon("moon-fb", [missing_only, {"source": "time.hour", "in": DARK_FALLBACK}]),
        {"id": "cloud", "type": "image", "x": -128, "y": 86, "source": "images/cloud.png",
         "bind": {"x": {"source": "time.minute", "input": [0, 59], "output": [-128, 240]}},
         "show": [{"source": "wx.code", "in": cloud_codes}]},
        {"id": "cloud-dark", "type": "image", "x": 240, "y": -60, "source": "images/cloud-dark.png",
         "bind": {"x": {"source": "time.minute", "input": [0, 59], "output": [240, -128]},
                  "y": when_overcast(66, -60)}},
        {"id": "ship", "type": "image", "x": -40, "y": scr(HORIZON) - 18, "source": "images/ship.png",
         "bind": {"x": {"source": "time.second", "input": [0, 59], "output": [-36, 240]}},
         "show": [{"source": "time.minute", "in": [[30, 30]]}]},
        # The gull flies only when the feed says it is day: with no feed it could be night. It
        # roosts in bad weather too, when its flight would cross the rain
        # and have the TV redraw both.
        {"id": "gull", "type": "animation", "x": 250, "y": 104, "width": gw, "height": gh,
         "source": "animations/gull", "frames": 2, "fps": 4, "loop": True,
         "bind": {"x": {"source": "time.second", "input": [0, 59], "output": [250, -20]},
                  "y": when_overcast(-60, 104)},
         "show": [{"source": "time.minute", "every": 5, "in": [[2, 2]]},
                  {"source": "wx.day", "in": [[1, 1]]}]},
        {"id": "palm-day", "type": "image", "x": scr(palms["day"][0]), "y": scr(palms["day"][1]),
         "source": "images/palm-day.png",
         "show": [by_day]},
        {"id": "palm-night", "type": "image", "x": scr(palms["night"][0]), "y": scr(palms["night"][1]),
         "source": "images/palm-night.png",
         "show": [by_night]},
        {"id": "palm-night-fb", "type": "image", "x": scr(palms["night"][0]), "y": scr(palms["night"][1]),
         "source": "images/palm-night.png",
         "show": [missing_only, {"source": "time.hour", "in": DARK_FALLBACK}]},
    ]
    if eggs:
        at = [l["id"] for l in layers].index("ship") + 1
        layers[at:at] = [
            # 19 September: pirates, in front of the usual ship
            {"id": "pirates", "type": "image", "x": -40, "y": scr(HORIZON) - 34, "source": "images/pirates.png",
             "bind": {"x": {"source": "time.second", "input": [0, 59], "output": [-36, 240]}},
             "show": [{"source": "time.month", "in": [[9, 9]]}, {"source": "time.day", "in": [[19, 19]]}, {"source": "time.minute", "in": [[30, 30]]}]},
            # 3:33 PM: a whale, right of the castaway's box
            {"id": "whale", "type": "animation", "x": -240, "y": 132, "width": whw, "height": whh,
             "source": "animations/whale", "frames": n_whale, "fps": 1, "loop": True,
             "bind": in_hours(190, 132, 15, 15), "show": [{"source": "time.minute", "in": [[33, 33]]}]}]
    if edition == "christmas":            # it always snows, so the gull always roosts
        layers = [l for l in layers if l["id"] != "gull"]
    layers += art_layers
    if party:                                   # fireworks from 8 PM to 1 AM
        layers.append({"id": edition + "-fireworks", "type": "animation", "x": fwx, "y": fwy, "width": fww,
                       "height": fwh, "source": "animations/fireworks", "frames": 8, "fps": FIREWORKS_FPS, "loop": True,
                       "show": [{"source": "time.hour", "in": [[0, 0], [20, 23]]}]})
    if edition in ("july4", "anniversary"):     # fireworks from 8 PM, parked by the hour until then
        layers.append({"id": edition + "-fireworks", "type": "animation", "x": -240, "y": fwy, "width": fww,
                       "height": fwh, "source": "animations/fireworks", "frames": 8, "fps": FIREWORKS_FPS,
                       "loop": True, "bind": {"x": in_hours(fwx, fwy, 20, 23)["x"]}})

    def parked_castaway(id_, first, last, stops):
        """Off-screen by the clock outside those hours, which saves a show rule."""
        layer = castaway(id_, [[first, last]], stops)
        del layer["show"]
        layer["bind"].update(in_hours(layer["x"], layer["y"], first, last))
        layer["x"] = -240                 # and before the clock is set
        return layer
    daytime = [castaway("daytime", [[11, 11], [13, 14]], DAYTIME, missing=True)]    # and before the clock is set
    if eggs:                              # one or the other, by the wind; calm when there is no weather
        windy = castaway("windy", [[11, 11], [13, 14]], WINDY, missing=True)
        y = windy["y"]
        daytime[0]["bind"]["y"] = {"source": "wx.wind", "input": [WIND_KMH - 1, WIND_KMH], "output": [y, 479]}
        windy["bind"]["y"] = {"source": "wx.wind", "input": [WIND_KMH - 1, WIND_KMH], "output": [479, y]}
        windy["y"] = 479
        daytime.append(windy)
    layers += [
        {"id": "raft", "type": "animation", "x": scr(raft_box[0]), "y": scr(raft_box[1]), "width": raw,
         "height": rah, "source": "animations/raft", "frames": n_raft, "fps": 1, "loop": True,
         "bind": {"frame": {"source": "time.day",
                            "stops": [{"at": day, "frame": k} for k, day in enumerate(RAFT_DAYS)]}}},
        # Friday the 13th: a shark fin circles past
        {"id": "shark", "type": "image", "x": 250, "y": 206, "source": "images/shark.png",
         "bind": {"x": {"source": "time.second", "input": [0, 59], "output": [250, -24]}},
         "show": [{"source": "time.weekday", "in": [[5, 5]]}, {"source": "time.day", "in": [[13, 13]]}]},
        {"id": "foam", "type": "animation", "x": scr(ISLAND_C[0] - 30), "y": scr(ISLAND_C[1] - 9 + foam_y),
         "width": fw, "height": fh, "source": "animations/foam", "frames": 4, "fps": FOAM_FPS, "loop": True},
        parked_castaway("morning", 7, 10, MORNING),
        *daytime,
        parked_castaway("lunch", 12, 12, LUNCH),
        parked_castaway("afternoon", 15, 16, AFTERNOON),
        parked_castaway("evening", 17, 19 if fireworks else 21, EVENING),
        *([castaway("late", LATE_H, PARTY if party else EVENING, fps=LATE_FPS)] if fireworks else []),
        {"id": "sleeper", "type": "animation", "x": scr(BOX[0]), "y": scr(BOX[1]), "width": cw,
         "height": ch, "source": "animations/sleep", "frames": 4, "fps": 1, "loop": True,
         "show": [{"source": "time.hour", "in": NIGHT_H}]},
        {"id": "rain", "type": "animation", "x": 0, "y": scr(PRECIP_Y), "width": rw, "height": rh,
         "source": "animations/rain", "frames": RAIN_FRAMES, "fps": PRECIP_FPS, "loop": True,
         "show": [{"source": "wx.code", "in": rain_codes}]},
    ]
    snow = {"id": "snow", "type": "animation", "x": 0, "y": scr(PRECIP_Y), "width": rw, "height": rh,
            "source": "animations/snow", "frames": SNOW_FRAMES, "fps": PRECIP_FPS, "loop": True}
    if edition != "christmas":            # Christmas snows all the time, so not twice when it snows
        snow["show"] = [{"source": "wx.code", "in": snow_codes}]
    layers.append(snow)
    # Windy: gusts across the sky band. Open-Meteo gives km/h in every variant (never shown).
    layers.append({"id": "wind", "type": "animation", "x": 0, "y": scr(WIND_Y), "width": ww, "height": wh,
                   "source": "animations/wind", "frames": WIND_FRAMES, "fps": 4, "loop": True,
                   "show": [{"source": "wx.wind", "in": [[WIND_KMH, 999]]}]})
    # No fresh weather for a while, so most likely no Wi-Fi: themes cannot read that itself. Before
    # the first fetch there is no age and no icon; the temperature reads "--C" then.
    # (A `y` binding would save the rule, but stheme.py refuses `.age` in bindings.)
    if not weather:
        layers.append({"id": "offline", "type": "image", "x": 204, "y": 78, "source": "images/offline.png",
                       "show": [{"source": "wx.age", "in": [[STALE_MIN, None]]}]})
    if clock == 24:
        layers += text("time", 10, 8, "{HH}:{MM}", 40, "#fffbe8")
    else:
        layers += text("time", 10, 8, "{hh}:{MM}", 40, "#fffbe8")
        layers += text("ampm", 164, 32, "{AMPM}", 16, "#ffe08a")
    layers += text("date", 12, 56, "{WD} {DD} {MON}", 16, "#fff1c9")
    # cold blue below 3 C / 37 F, warm yellow from 22 C / 72 F, hot orange from 28 C / 82 F
    temp_stops = [-50, 3, 22, 28] if units == "c" else [-58, 37, 72, 82]
    layers += text("temp", 230, 56, "{wx.temp}" + units.upper(), 16, "#ffffff", anchor="top-right", bind={
        "color": {"source": "wx.temp", "stops": [
            {"at": at, "value": v} for at, v in zip(temp_stops, ["#9fd8ff", "#ffffff", "#ffd36b", "#ff8a65"])]}})
    if weather:
        layers = force_weather(layers, weather, DARK_FALLBACK)

    if demo:
        layers = demo_layers(layers)

    theme = {
        "spec": 2,
        "theme": {"id": theme_id, "name": theme_name, "author": "dotdavid", "version": VERSION},
        "display": {"width": 240, "height": 240, "background": "#40a0f0"},
        "data": [{
            "id": "wx", "interval": 900, "location": True,
            # Not https: the firmware allows a fetch 3 seconds in all, and on a TV https always failed.
            "url": "http://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                   "&current=temperature_2m,weather_code,is_day,wind_speed_10m"
                   + ("&temperature_unit=fahrenheit" if units == "f" else ""),
            "fields": [{"id": "temp", "path": "current.temperature_2m", "decimals": 0},
                       {"id": "wind", "path": "current.wind_speed_10m", "decimals": 0},
                       {"id": "code", "path": "current.weather_code"},
                       {"id": "day", "path": "current.is_day"}]}],
        "layers": layers,
    }
    if demo:                                        # no weather, so nothing to fetch or allow
        del theme["data"]
    # One layer per line: readable and diffable, and well under the 16 KiB the
    # firmware tools allow for theme.json on disk (fully indented JSON is not).
    def one(v):
        return json.dumps(v, separators=(", ", ": "))
    body = ",\n".join(f'  "{k}": {one(v)}' for k, v in theme.items() if k != "layers")
    lays = ",\n".join("    " + one(l) for l in theme["layers"])
    (out / "theme.json").write_text("{\n" + body + ',\n  "layers": [\n' + lays + "\n  ]\n}\n")
    print(f"wrote {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out} ({len(layers)} layers, {n_acts} activity frames)")
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--edition", choices=[e for e in EDITIONS if e], help="build one holiday edition")
    ap.add_argument("--units", choices=UNITS, default="c", help="temperature in Celsius or Fahrenheit")
    ap.add_argument("--clock", type=int, choices=CLOCKS, default=12, help="12- or 24-hour clock")
    ap.add_argument("--demo", action="store_true", help="build the demo: every scene in two minutes")
    ap.add_argument("--all", action="store_true", help="build every edition in every variant, and the demo")
    ap.add_argument("--force-weather", choices=FORCED_WEATHER, metavar="WEATHER",
                    help="test build that always shows this weather, installed beside the real theme: "
                         + ", ".join(FORCED_WEATHER))
    args = ap.parse_args()
    if args.all and args.force_weather:
        ap.error("--force-weather makes a single test build; it cannot be combined with --all")
    if args.demo and (args.all or args.edition or args.force_weather or args.units != "c" or args.clock != 12):
        ap.error("--demo makes one build of the everyday theme; it cannot be combined with other options")
    if args.demo or args.all:
        build(demo=True)
    if args.all:
        for ed in EDITIONS:
            for u in UNITS:
                for c in CLOCKS:
                    build(ed, u, c)
    elif not args.demo:
        build(args.edition, args.units, args.clock, weather=args.force_weather)
