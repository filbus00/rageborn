# The camp redrawn (2026-11-28, the owner: "rework the camp. Rework the assets and make them look better. Remove the trees
# in the camp and build palisade wall around the camp. Outside the palisade there should be a forest with new tree
# assets"): every camp piece drawn again with item_kit.py's rounded shading (parts lit as forms from the top left, five
# hue-shifted tones, a coloured outline, a dark line where parts overlap), at the camp's own size (each drawn pixel 2 game
# pixels), under the same names, so the layout and footprints are unchanged; and new pieces: the palisade (a section of
# sharpened logs lashed together, and its gate) and the forest outside it at night (three pines, three broadleaves).
# The keepers and the wolf stay camp_people.py's. Writes Resources/Art/World/<name>.png and their lines in
# camp_art_sizes.txt, and a preview, ArtSource/pixel/previews/camp_art_v2.png.
# Run: python3 ArtSource/pixel/sixteen/camp_art_v2.py
import os, sys, math, random
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from item_kit import Pic, M, ramp, fixed, write_png  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ART = os.path.join(P, "Assets", "_Project", "Resources", "Art", "World")
SCALE = 2

C = M  # the kit looks materials up in M: the camp's own are added to it
C.update({
    "canvas": ramp("3e6e44"), "canvas_dark": ramp("2c4e34"), "trim": ramp("9a2a26"), "bark": ramp("5a3a24"),
    "bark_dark": ramp("3a2618"), "plank": ramp("8a6038"), "plank_dark": ramp("5e4028"), "stone": ramp("6a6a78", warm=False),
    "stone_dark": ramp("4a4a58", warm=False), "slate": ramp("4a5a6a", warm=False), "earth": ramp("4a3a28"),
    "straw": ramp("c8a050"), "paper": ramp("d8c8a0"), "lantern": ramp("ffb040"), "pine": ramp("1e4a34"),
    "pine_dark": ramp("16382a"), "pine_teal": ramp("1a4a48"), "oak": ramp("2e5a2a"), "oak_dark": ramp("22441e"),
    "oak_autumn": ramp("8a5a1e"), "rope": ramp("b0905a"), "water": ramp("2e5a7a", warm=False),
})


def P_(w, h):
    return Pic(w, h)


# --- The palisade ----------------------------------------------------------------------------------------------------------
def palisade(seed=1):
    """A section of the wall: three sharpened logs lashed together with rope, their bark lit on the left, standing in a
    bank of earth."""
    p = P_(18, 34)
    rnd = random.Random(seed)
    for k, x in enumerate((3.5, 9, 14.5)):
        top = 4 + rnd.randint(0, 3)
        log = p.rect(x - 2.6, top + 3, x + 2.6, 31) | p.poly([(x - 2.6, top + 3.5), (x, top - 1), (x + 2.6, top + 3.5)])
        p.part(log, "bark" if k != 1 else "bark_dark", round_=2.5, tex=0.25, seed=seed * 7 + k)
        p.line([(x - 0.5, top + 6), (x - 0.5, 28)], "bark", 0)
        p.part(p.poly([(x - 1.2, top + 1.6), (x, top - 0.6), (x + 1.2, top + 1.6)]), "pale_wood", round_=1, edge=False)
    for y in (13, 23):
        p.part(p.stroke([(1, y), (17, y + 1)], 2), "rope", round_=1, tex=0.2)
    p.part(p.ellipse(9, 32.5, 9, 2.4), "earth", round_=1.5, tex=0.2)
    return p.finish()


def palisade_gate():
    """The gate: two tall posts with a beam across, the company's banner hanging over a barred door of planks."""
    p = P_(34, 44)
    for x in (4, 30):
        p.part(p.rect(x - 3, 6, x + 3, 42) | p.poly([(x - 3, 6.5), (x, 1), (x + 3, 6.5)]), "bark_dark", round_=2.5, tex=0.25, seed=x)
    p.part(p.rect(1, 9, 33, 13, 1), "bark", round_=2, tex=0.2)
    door = p.rect(7, 14, 27, 42)
    p.part(door, "plank_dark", round_=3, tex=0.2)
    for x in range(11, 27, 4):
        p.line([(x, 15), (x, 41)], "plank_dark", 0)
    p.part(p.stroke([(7, 22), (27, 34)], 2.6), "plank", round_=1)
    p.part(p.rect(7, 27, 27, 29), "iron", round_=1)
    p.part(p.poly([(13, 13), (21, 13), (21, 25), (17, 22), (13, 25)]), "red", round_=2)
    p.part(p.stroke([(15, 18), (19, 18)], 1.4), "gold", round_=1, edge=False)
    p.part(p.ellipse(17, 43, 17, 2), "earth", round_=1)
    return p.finish()


# --- The forest outside ----------------------------------------------------------------------------------------------------
def pine(variant):
    """A tall pine at night: four tiers of boughs, each a drooping fan lit on its left, a dark trunk below."""
    rnd = random.Random(variant * 13 + 1)
    tones = ["pine", "pine_dark", "pine_teal"][variant % 3]
    h = 64 + variant * 4
    p = P_(36, h)
    p.part(p.rect(16, h - 14, 20, h - 2), "bark_dark", round_=2, tex=0.2)
    tiers = 5
    for t in range(tiers):
        y0 = 4 + t * (h - 20) / tiers
        y1 = y0 + (h - 20) / tiers + 6
        half = 5 + t * 3.0 + rnd.uniform(-0.5, 0.5)
        fan = p.poly([(18, y0), (18 + half, y1 - 1), (18 + half * 0.4, y1 - 3), (18, y1), (18 - half * 0.4, y1 - 3), (18 - half, y1 - 1)])
        p.part(fan, tones, round_=4, tex=0.18, seed=variant * 9 + t)
    return p.finish()


def broadleaf(variant):
    """A broad tree at night: a crown of clustered rounds, lit up and left, darker toward its foot, on a bent trunk."""
    rnd = random.Random(variant * 31 + 5)
    tones = ["oak", "oak_dark", "oak_autumn"][variant % 3]
    p = P_(44, 58)
    trunk = p.stroke([(22, 56), (21, 44), (23, 34)], 6, 4)
    p.part(trunk, "bark", round_=2, tex=0.2)
    p.part(p.stroke([(22, 42), (14, 34)], 3, 2), "bark", round_=1)
    blobs = [(22, 21, 15, 12)] + [(22 + rnd.uniform(-14, 14), 21 + rnd.uniform(-14, 9), rnd.uniform(5, 9), rnd.uniform(4.5, 7)) for _ in range(9)]
    blobs.sort(key=lambda b: b[1])
    for k, (cx, cy, rx, ry) in enumerate(blobs):
        p.part(p.ellipse(cx, cy, rx, ry), tones, round_=5, tex=0.2, seed=variant * 11 + k)
    return p.finish()


# --- The camp's pieces -----------------------------------------------------------------------------------------------------
def tent(flip=False):
    """A bell tent in the company's green: seams down it, a patch stitched on, a red band at its hem, the door flap tied
    back on a warm lit inside, a pennant on its pole, guy ropes to stakes."""
    p = P_(42, 34)
    body = p.poly([(3, 30), (8, 17), (21, 2), (34, 17), (39, 30)])
    p.part(body, "canvas", round_=9, tex=0.07, seed=3)
    for x in (8, 14, 28, 34):
        p.line([(21, 3), (x, 29)], "canvas", 0)
    patch = p.rect(28, 18, 33, 22, 1)
    p.part(patch, "canvas_dark", round_=1.5)
    for x in range(28, 34, 2):
        p.dot(x, 18, "paper", 1)
    p.part(p.poly([(3, 30), (5, 26), (37, 26), (39, 30)]), "trim", round_=2)
    for x in range(6, 37, 3):
        p.dot(x, 27, "trim", 4)
    p.part(p.poly([(16, 30), (21, 13), (26, 30)]), fixed("5a2a10", "8a4418", "c06a24", "e89a3a", "ffc860"), round_=4, edge=False)
    p.part(p.poly([(19, 30), (21, 22), (23, 30)]), fixed("3a1c0c", "4a2410", "5a2c14", "6a3418", "7a3c1c"), flat=True, edge=False)
    p.part(p.poly([(21, 13), (26, 30), (29, 30), (24, 16)]), "canvas_dark", round_=2)
    p.part(p.poly([(21, 13), (16, 30), (14, 30), (19, 16)]), "canvas_dark", round_=2, bias=0.15)
    p.part(p.stroke([(24, 21), (27, 21)], 1.2), "rope", round_=1, edge=False)
    p.part(p.rect(20.5, 0, 21.5, 4), "bark", round_=1)
    p.part(p.poly([(21.5, 0), (28, 1.5), (25, 2.5), (28, 3.5), (21.5, 4)]), "red", round_=1)
    for a, b in (((3, 28), (0, 33)), ((39, 28), (41, 33)), ((9, 18), (2, 33))):
        p.part(p.stroke([a, b], 1.1), "rope", round_=1, edge=False)
    pic = p.finish()
    if flip:
        pic.rgb, pic.alpha = pic.rgb[:, ::-1], pic.alpha[:, ::-1]
    return pic


def fire():
    """The camp fire: a ring of stones, crossed logs glowing at their ends, three tongues of flame round a white-hot core,
    embers lifting off it, a pot hung on a tripod beside it."""
    p = P_(32, 28)
    for k in range(10):
        a = k / 10 * math.tau
        p.part(p.ellipse(15 + 10 * math.cos(a), 22 + 4 * math.sin(a), 2.8, 2.0), "stone", round_=1.5, tex=0.2, seed=k)
    p.part(p.stroke([(7, 23), (23, 18)], 3.4), "bark", round_=1.5, tex=0.2)
    p.part(p.stroke([(8, 18), (23, 23)], 3.4), "bark_dark", round_=1.5, tex=0.2)
    for x, y in ((7, 23), (23, 18), (8, 18), (23, 23)):
        p.dot(x, y, "ember", 3)
    flame = fixed("b8301a", "e85a1e", "ff8a2a", "ffc040", "ffe680")
    for pts in (((8, 21), (10, 13), (12, 8), (14, 14), (15, 21)), ((15, 21), (16, 12), (17, 2), (19, 11), (21, 21)),
                ((19, 21), (21, 14), (23, 9), (24, 15), (24, 21))):
        p.part(p.poly(list(pts)), flame, round_=3, edge=False)
    p.part(p.poly([(12, 21), (14, 14), (16.5, 7), (19, 14), (20, 21)]), fixed("ffd84a", "ffe070", "fff0a0", "fff8c8", "ffffff"), round_=3, edge=False)
    for x, y in ((11, 3), (20, 1), (24, 5), (14, 0)):
        p.dot(x, y, "ember", 4)
    p.part(p.stroke([(27, 5), (24, 24)], 1.2) | p.stroke([(27, 5), (31, 24)], 1.2), "bark_dark", round_=1, edge=False)
    p.part(p.ellipse(27, 13, 3.4, 3), "iron", round_=2)
    p.part(p.stroke([(27, 5), (27, 10)], 1), "iron", round_=1, edge=False)
    return p.finish()


def bench():
    p = P_(24, 11)
    p.part(p.poly([(1, 6), (22, 1), (23, 4), (2, 9)]), "plank", round_=2, tex=0.2)
    for x, y in ((4, 7), (19, 3)):
        p.part(p.rect(x, y, x + 1.5, y + 3.5), "plank_dark", round_=1)
    return p.finish()


def forge():
    """Thorin's forge: a stone hearth glowing at its mouth, a chimney with sparks, an anvil on its stump, a roof of slate."""
    p = P_(46, 40)
    p.part(p.rect(26, 2, 36, 26, 1), "stone_dark", round_=4, tex=0.2, seed=1)
    for y in range(5, 26, 4):
        p.line([(26, y), (36, y)], "stone_dark", 0)
    p.part(p.rect(18, 18, 42, 36, 2), "stone", round_=5, tex=0.2, seed=2)
    for y in range(22, 36, 4):
        p.line([(18, y), (42, y)], "stone", 0)
    p.part(p.ellipse(30, 30, 5.5, 4), fixed("6a1a08", "b8401a", "ff7a2a", "ffb040", "ffe080"), round_=3, edge=False)
    p.part(p.poly([(2, 16), (24, 6), (46, 14), (44, 18), (24, 11), (4, 20)]), "slate", round_=3, tex=0.15)
    for x in (5, 41):
        p.part(p.rect(x - 1, 17, x + 1, 38), "bark", round_=1)
    p.part(p.rect(6, 30, 12, 38, 1), "bark", round_=2, tex=0.2)
    p.part(p.poly([(4, 27), (14, 27), (13, 30), (5, 30)]) | p.rect(7, 30, 11, 31), "iron", round_=2)
    p.part(p.stroke([(14, 26), (17, 21)], 1.4), "bark_dark", round_=1, edge=False)
    p.part(p.rect(15.5, 19, 18.5, 22), "iron", round_=1)
    return p.finish()


def fence(alongx=True):
    p = P_(34, 22)
    if alongx:
        a, b = (2, 18), (32, 6)
    else:
        a, b = (2, 6), (32, 18)
    for t in (0.0, 0.5, 1.0):
        x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        p.part(p.rect(x - 1.5, y - 8, x + 1.5, y + 3, 1), "bark", round_=1.5, tex=0.2)
    for off in (-6, -2):
        p.part(p.stroke([(a[0], a[1] + off), (b[0], b[1] + off)], 2.2), "plank", round_=1, tex=0.2)
    return p.finish()


def trough():
    p = P_(20, 11)
    p.part(p.poly([(1, 3), (18, 1), (19, 7), (2, 10)]), "plank_dark", round_=2, tex=0.2)
    p.part(p.poly([(3, 4), (17, 2.5), (17.5, 4.5), (3.5, 6)]), "water", round_=1, shine=True)
    return p.finish()


def target():
    p = P_(18, 26)
    p.part(p.stroke([(5, 25), (9, 10)], 1.6) | p.stroke([(13, 25), (9, 10)], 1.6), "bark", round_=1)
    p.part(p.ellipse(9, 10, 8, 8), "straw", round_=4, tex=0.25)
    for r, c in ((6, "paper"), (4, "red"), (2, "paper")):
        p.part(p.ellipse(9, 10, r, r), c, round_=2)
    p.part(p.ellipse(9, 10, 1, 1), "red", round_=1)
    p.part(p.stroke([(9, 9), (15, 4)], 1.2), "pale_wood", round_=1, edge=False)
    p.dot(15, 3, "red", 2)
    return p.finish()


def dummy():
    p = P_(16, 28)
    p.part(p.rect(7, 12, 9, 27), "bark", round_=1)
    p.part(p.rect(2, 12, 14, 14), "bark", round_=1)
    p.part(p.ellipse(8, 17, 5, 6), "straw", round_=3, tex=0.3)
    p.part(p.ellipse(8, 7, 3.6, 4), "straw", round_=2, tex=0.3)
    p.part(p.stroke([(3, 16), (13, 18)], 1.6), "rope", round_=1)
    p.part(p.ellipse(8, 17, 2, 2), "red", round_=1)
    return p.finish()


def cart():
    """The supply cart: a plank bed under a weathered canvas cover on hoops, lashed down, a big spoked wheel with an iron
    rim, its shafts resting on the ground, a barrel and a sack loaded at the tail."""
    p = P_(44, 30)
    p.part(p.poly([(6, 20), (28, 14), (40, 19), (18, 26)]), "plank", round_=2, tex=0.2)
    p.part(p.poly([(6, 20), (18, 26), (18, 29), (6, 23)]), "plank_dark", round_=2)
    p.part(p.poly([(18, 26), (40, 19), (40, 22), (18, 29)]), "plank_dark", round_=2, bias=-0.2)
    cover = fixed("6a5a3e", "8a7650", "b09a6a", "cdb888", "e4d4a8")
    p.part(p.ellipse(24, 14, 13, 9) & p.poly([(0, 0), (44, 0), (44, 22), (0, 22)]), cover, round_=7, tex=0.12)
    for x in (16, 23, 30):
        p.line([(x, 6 + abs(x - 23) // 3), (x - 3, 20)], cover, 0)
    p.part(p.stroke([(12, 17), (36, 9)], 1.2), "rope", round_=1, edge=False)
    p.part(p.ellipse(37, 17, 3.2, 3.8), "plank_dark", round_=2, tex=0.2)
    p.part(p.stroke([(34, 15), (40, 15)], 1), "iron", round_=1, edge=False)
    p.part(p.stroke([(2, 16), (10, 22)], 2.4), "bark", round_=1)
    p.part(p.stroke([(4, 13), (11, 19)], 2.0), "bark", round_=1, bias=0.1)
    wheel = p.ellipse(15, 23, 7, 6.6) & ~p.ellipse(15, 23, 5, 4.6)
    p.part(wheel, "bark_dark", round_=1.5, tex=0.2)
    rim = p.ellipse(15, 23, 7, 6.6) & ~p.ellipse(15, 23, 6.2, 5.8)
    p.part(rim, "iron", round_=1, edge=False)
    for k in range(4):
        a = k / 4 * math.pi + 0.3
        p.part(p.stroke([(15 - math.cos(a) * 5, 23 - math.sin(a) * 4.6), (15 + math.cos(a) * 5, 23 + math.sin(a) * 4.6)], 1.2), "bark", round_=1, edge=False)
    p.part(p.ellipse(15, 23, 1.6, 1.6), "bronze", round_=1)
    return p.finish()


def crates():
    p = P_(26, 24)
    for (x0, y0, x1, y1) in ((2, 11, 12, 21), (12, 13, 22, 22), (5, 3, 13, 11)):
        p.part(p.rect(x0, y0, x1, y1), "plank", round_=3, tex=0.2)
        p.line([(x0, y0), (x1, y1)], "plank", 0)
        p.line([(x0, y1), (x1, y0)], "plank", 0)
    p.part(p.ellipse(19, 8, 4.2, 5.2), "plank_dark", round_=3, tex=0.2)
    for y in (6, 10):
        p.part(p.stroke([(15, y), (23, y)], 1.2), "iron", round_=1, edge=False)
    p.part(p.stroke([(3, 16), (8, 16)], 1.2), "red", round_=1, edge=False)
    return p.finish()


def lamp():
    p = P_(9, 28)
    p.part(p.rect(3.5, 8, 5, 27), "bark", round_=1)
    p.part(p.stroke([(4, 8), (7, 5)], 1.2), "bark", round_=1)
    p.part(p.rect(4.5, 5, 8.5, 11, 1), "iron", round_=1.5)
    p.part(p.rect(5.5, 6.5, 7.5, 9.5), "lantern", round_=1, edge=False, shine=True)
    return p.finish()


def banner():
    p = P_(14, 36)
    p.part(p.rect(3, 0, 4.5, 35), "bark", round_=1)
    flag = p.poly([(5, 3), (12, 4.5), (12, 22), (8.5, 19), (5, 22)])
    p.part(flag, "canvas", round_=3, tex=0.05)
    p.part(p.rect(5, 3, 12, 4.5), "trim", round_=1)
    p.part(p.stroke([(7, 12), (11, 12)], 1.2), "trim", round_=1, edge=False)
    p.part(p.poly([(10, 10.5), (12, 12), (10, 13.5)]), "trim", round_=1, edge=False)
    return p.finish()


def grave():
    """The grave of the fallen: a carved stone with the company's arrow, a cairn, candles and wreaths of flowers."""
    p = P_(44, 30)
    p.part(p.ellipse(22, 26, 21, 4), "earth", round_=2, tex=0.2)
    p.part(p.rect(14, 4, 30, 26) | p.ellipse(22, 6, 8, 5), "stone", round_=6, tex=0.15, seed=4)
    p.line([(18, 14), (26, 14)], "stone", 0)
    p.line([(22, 10), (22, 22)], "stone", 0)
    p.part(p.poly([(20, 10), (22, 7), (24, 10)]), "stone_dark", round_=1, edge=False)
    for k, x in enumerate((6, 9, 34, 37)):
        p.part(p.ellipse(x, 24 - k % 2, 2.8, 2.2), "stone_dark", round_=1.5)
    for x in (11, 33, 28, 16):
        p.part(p.rect(x, 21, x + 1, 25), "paper", round_=1, edge=False)
        p.dot(x, 20, "lantern", 4)
    for x, c in ((18, "red"), (20, "gold"), (25, "red"), (27, "paper")):
        p.part(p.ellipse(x, 25, 1.4, 1.2), c, round_=1, edge=False)
    return p.finish()


def billboard():
    """The contracts billboard: a roofed board on two posts, notices pinned on it, one sealed in red, a lantern."""
    p = P_(36, 36)
    for x in (5, 31):
        p.part(p.rect(x - 1.5, 8, x + 1.5, 35), "bark", round_=1.5, tex=0.2)
    p.part(p.poly([(1, 8), (18, 1), (35, 8), (33, 10), (18, 4), (3, 10)]), "slate", round_=2, tex=0.15)
    p.part(p.rect(4, 10, 32, 28, 1), "plank_dark", round_=3, tex=0.2)
    rnd = random.Random(3)
    for k, (x, y, w, h) in enumerate(((6, 12, 7, 8), (14, 11, 8, 6), (23, 13, 7, 9), (9, 21, 9, 6), (20, 20, 8, 6))):
        p.part(p.rect(x, y, x + w, y + h), "paper", round_=2, tex=0.05, seed=k)
        for ly in range(y + 2, y + h - 1, 2):
            p.line([(x + 1, ly), (x + w - 1 - rnd.randint(0, 2), ly)], "paper", 0)
    p.part(p.ellipse(17.5, 15, 1.6, 1.6), "red", round_=1, edge=False)
    p.part(p.rect(32, 12, 35, 17, 1), "iron", round_=1)
    p.part(p.rect(32.8, 13, 34.2, 16), "lantern", round_=1, edge=False, shine=True)
    return p.finish()


PIECES = {
    "camp_billboard": (billboard, 4), "camp_tent_1": (lambda: tent(False), 4), "camp_tent_2": (lambda: tent(True), 4),
    "camp_fire": (fire, 7), "camp_bench": (bench, 3), "camp_forge": (forge, 6), "camp_fence_x": (lambda: fence(True), 5),
    "camp_fence_y": (lambda: fence(False), 5), "camp_trough": (trough, 3), "camp_target": (target, 3),
    "camp_dummy": (dummy, 3), "camp_cart": (cart, 5), "camp_crates": (crates, 4), "camp_lamp": (lamp, 2),
    "camp_banner": (banner, 2), "camp_grave": (grave, 6),
    "camp_palisade_1": (lambda: palisade(1), 2), "camp_palisade_2": (lambda: palisade(2), 2), "camp_palisade_3": (lambda: palisade(3), 2),
    "camp_gate": (palisade_gate, 2),
    **{f"camp_pine_{k + 1}": ((lambda k=k: pine(k)), 3) for k in range(3)},
    **{f"camp_broadleaf_{k + 1}": ((lambda k=k: broadleaf(k)), 3) for k in range(3)},
}


def main():
    sizes_path = os.path.join(HERE, "camp_art_sizes.txt")
    lines = [l for l in open(sizes_path).read().splitlines() if l.strip()]
    made = []
    for name, (make, foot) in PIECES.items():
        pic = make()
        arr = pic.rgba()
        big = np.repeat(np.repeat(arr, SCALE, 0), SCALE, 1)
        write_png(os.path.join(ART, name + ".png"), big)
        h, w = arr.shape[:2]
        entry = f"World/{name} {w * SCALE} {h * SCALE} {w * SCALE / 2:g} {foot * SCALE:g}"
        lines = [l for l in lines if l.split(" ")[0] != f"World/{name}"] + [entry]
        made.append(arr)
    with open(sizes_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    # Preview: every piece on a dark green, in rows.
    bg = np.array([22, 40, 28, 255], np.uint8)
    rows, row, width = [], [], 0
    for a in made:
        if width + a.shape[1] + 4 > 300:
            rows.append(row); row, width = [], 0
        row.append(a); width += a.shape[1] + 4
    rows.append(row)
    strips = []
    for r in rows:
        hgt = max(a.shape[0] for a in r) + 4
        strip = np.tile(bg, (hgt, 300, 1))
        x = 2
        for a in r:
            h, w = a.shape[:2]
            region = strip[hgt - h - 2:hgt - 2, x:x + w]
            region[:] = np.where(a[..., 3:4] > 0, a, region)
            x += w + 4
        strips.append(strip)
    sheet = np.concatenate(strips, 0)
    write_png(os.path.join(P, "ArtSource", "pixel", "previews", "camp_art_v2.png"), np.repeat(np.repeat(sheet, 3, 0), 3, 1))
    print("wrote", len(PIECES), "pieces")


if __name__ == "__main__":
    main()
