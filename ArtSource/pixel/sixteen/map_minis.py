# The contracts map's miniatures (2026-11-28, the owner: "render a small minature of the forest, the dungeon, the cave
# etc."): each contract's setting as a little isometric diorama on a slab of its own ground, 140 x 100 menu pixels, lit
# from the top left with item_kit.py's shading: the Thornwood (a patch of pines and autumn trees round a winding path, a
# tent and a camp fire), the Iron Gaol (a black stone fortress with towers, barred windows and a lit gate), the Burnt
# Library (a hall with its roof fallen in, its windows burning, smoke rising), the Rift Caves (a crag split by a glowing
# violet cave mouth, crystals round it). Writes ArtSource/ui/pixel/mini_<setting>.png and her pin, map_pin.png (Import Menu Art copies them), and
# a preview, ArtSource/pixel/previews/map_minis.png.
# Run: python3 ArtSource/pixel/sixteen/map_minis.py
import os, sys, math, random
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from item_kit import Pic, M, ramp, fixed, write_png  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(P, "ArtSource", "ui", "pixel")
W, H = 140, 100
CX, CY = 70, 60

M.update({
    "grass_m": ramp("3e6a34"), "grass_d": ramp("2a4a28"), "dirt_m": ramp("6a4a2a"), "dirt_d": ramp("4a3420"),
    "pine_m": ramp("1e5a3a"), "pine_t": ramp("1a4a48"), "oak_m": ramp("3a6a2a"), "autumn": ramp("b0601e"), "gold_l": ramp("d8a030"),
    "bark_m": ramp("5a3a22"), "canvas_m": ramp("3e6e44"), "trim_m": ramp("9a2a26"), "fire_m": ramp("ff8a2a"),
    "stone_w": ramp("5a5c68", warm=False), "stone_k": ramp("3a3c46", warm=False), "slate_m": ramp("3a4452", warm=False),
    "window": ramp("ffb040"), "night_m": fixed("0a0a10", "0e0e14", "121218", "16161c", "1a1a20"),
    "ash_m": ramp("5a524a"), "ash_d": ramp("3e3832"), "beam": ramp("3a2418"), "smoke": ramp("6a6470", warm=False),
    "rock_m": ramp("3e3448"), "rock_d": ramp("2a2232"), "crystal_m": ramp("9a5ae8"), "crystal_c": ramp("5ab0e8"),
    "glow_v": ramp("c08aff"), "water_m": ramp("2e5a7a", warm=False),
})


def iso(u, v, z=0.0, cx=CX, cy=CY):
    """A point on the slab: u along its right-down edge, v along its left-down edge, z up."""
    return (cx + (u - v), cy + (u + v) * 0.5 - z)


def slab(p, top, side_l, side_r, half=34, depth=9):
    """The diorama's slab of ground: a diamond top and its two earth faces below."""
    a, b, c, d = iso(-half, -half), iso(half, -half), iso(half, half), iso(-half, half)
    p.part(p.poly([d, c, (c[0], c[1] + depth), (d[0], d[1] + depth)]), side_l, round_=2, tex=0.25, seed=1, bias=-0.15)
    p.part(p.poly([b, c, (c[0], c[1] + depth), (b[0], b[1] + depth)]), side_r, round_=2, tex=0.25, seed=2, bias=-0.35)
    p.part(p.poly([a, b, c, d]), top, round_=10, tex=0.2, seed=3)


def box(p, u0, u1, v0, v1, h, top, left, right, roof=None):
    """A building's block in iso: its top face, its two walls toward the viewer."""
    pl = [iso(u0, v1, 0), iso(u1, v1, 0), iso(u1, v1, h), iso(u0, v1, h)]
    pr = [iso(u1, v0, 0), iso(u1, v1, 0), iso(u1, v1, h), iso(u1, v0, h)]
    pt = [iso(u0, v0, h), iso(u1, v0, h), iso(u1, v1, h), iso(u0, v1, h)]
    p.part(p.poly(pl), left, round_=2, tex=0.2, seed=int(u0 * 7 + v0), bias=0.05)
    p.part(p.poly(pr), right, round_=2, tex=0.2, seed=int(u1 * 5 + v1), bias=-0.25)
    p.part(p.poly(pt), top, round_=3, tex=0.15, seed=int(h))


def pine(p, x, y, s=1.0, mat="pine_m"):
    p.part(p.rect(x - 0.6, y - 2 * s, x + 0.6, y + 1), "bark_m", round_=1, edge=False)
    for t in range(3):
        top = y - (10 - t * 3) * s
        p.part(p.poly([(x, top), (x + (2.6 + t) * s, top + 5 * s), (x - (2.6 + t) * s, top + 5 * s)]), mat, round_=2, tex=0.12, seed=int(x * 3 + t))


def round_tree(p, x, y, s=1.0, mat="oak_m"):
    p.part(p.rect(x - 0.7, y - 3 * s, x + 0.7, y + 1), "bark_m", round_=1, edge=False)
    p.part(p.ellipse(x, y - 6 * s, 4.2 * s, 3.8 * s), mat, round_=3, tex=0.15, seed=int(x * 5))


def thornwood():
    p = Pic(W, H)
    slab(p, "grass_m", "dirt_m", "dirt_d")
    path = [iso(-34, 6), iso(-12, 2), iso(0, -6), iso(14, -4), iso(34, -14)]
    p.part(p.stroke(path, 4), "dirt_m", round_=1.5, tex=0.2)
    rnd = random.Random(4)
    spots = []
    for _ in range(46):
        u, v = rnd.uniform(-31, 31), rnd.uniform(-31, 31)
        x, y = iso(u, v)
        if min(math.dist((x, y), q) for q in path) < 7 or (abs(u - 10) < 8 and abs(v - 10) < 8):
            continue
        spots.append((y, x, rnd.random()))
    # The tent and the fire in a clearing, then the trees back to front.
    tx, ty = iso(10, 10)
    p.part(p.poly([(tx - 7, ty + 2), (tx, ty - 9), (tx + 7, ty + 2)]), "canvas_m", round_=3)
    p.part(p.poly([(tx - 2, ty + 2), (tx, ty - 4), (tx + 2, ty + 2)]), "night_m", flat=True, edge=False)
    p.part(p.rect(tx - 7, ty + 1, tx + 7, ty + 2), "trim_m", round_=1, edge=False)
    fx, fy = iso(4, 16)
    p.part(p.poly([(fx - 2, fy), (fx, fy - 5), (fx + 2, fy)]), "fire_m", round_=1, edge=False)
    for y, x, r in sorted(spots):
        if r < 0.55:
            pine(p, x, y, 1.0 + r * 0.4, "pine_m" if r < 0.3 else "pine_t")
        else:
            round_tree(p, x, y, 0.9 + (r - 0.55), "autumn" if r > 0.85 else "gold_l" if r > 0.75 else "oak_m")
    return p.finish()


def gaol():
    p = Pic(W, H)
    slab(p, "dirt_d", "stone_k", "stone_k")
    # The curtain wall round a yard, a keep at the back, towers at the corners.
    box(p, -20, 18, -24, -16, 16, "stone_w", "stone_k", "stone_w")
    box(p, -22, -14, -20, 18, 16, "stone_w", "stone_k", "stone_w")
    box(p, -12, 8, -12, 6, 26, "slate_m", "stone_k", "stone_w")
    box(p, 14, 22, -20, 18, 14, "stone_w", "stone_k", "stone_w")
    box(p, -18, 20, 14, 22, 14, "stone_w", "stone_k", "stone_w")
    for (u, v) in ((-24, -26), (20, -26), (-24, 20), (20, 20)):
        box(p, u, u + 8, v, v + 8, 24, "slate_m", "stone_k", "stone_w")
    # Barred windows on the keep and the front wall, lit within; the gate lit at the front.
    for (u, z) in ((-8, 18), (-2, 18), (4, 18), (-8, 10), (4, 10)):
        x, y = iso(u, 6, z)
        p.part(p.rect(x - 1, y - 2, x + 1, y + 1), "window", round_=1, edge=False, shine=True)
        p.line([(x, y - 2), (x, y + 1)], "night_m", 0)
    gx, gy = iso(0, 22, 0)
    p.part(p.rect(gx - 4, gy - 9, gx + 4, gy), "night_m", flat=True)
    p.part(p.ellipse(gx, gy - 9, 4, 2.4) & p.rect(gx - 4, gy - 12, gx + 4, gy - 9), "night_m", flat=True)
    for x in (gx - 2, gx, gx + 2):
        p.line([(x, gy - 10), (x, gy)], "stone_w", 3)
    for tx in (gx - 6, gx + 6):
        p.part(p.ellipse(tx, gy - 7, 1.2, 1.6), "fire_m", round_=1, edge=False)
    return p.finish()


def library():
    p = Pic(W, H)
    slab(p, "ash_m", "ash_d", "ash_d")
    box(p, -20, 20, -14, 10, 20, "ash_d", "stone_k", "stone_w")
    # The roof: a gable, fallen in at the back, its beams black against the fire.
    left = [iso(-20, 10, 20), iso(20, 10, 20), iso(20, -2, 32), iso(-20, -2, 32)]
    p.part(p.poly(left), "slate_m", round_=3, tex=0.2)
    hole = p.poly([iso(-6, 10, 20), iso(10, 10, 20), iso(10, 2, 28), iso(-6, 2, 28)])
    p.part(hole, fixed("5a1a08", "a8401a", "ff7a2a", "ffb040", "ffe080"), round_=3, edge=False)
    for u in (-4, 0, 4, 8):
        p.part(p.stroke([iso(u, 10, 20), iso(u, 2, 28)], 1.2), "beam", round_=1, edge=False)
    for (u, z) in ((-14, 8), (-6, 8), (2, 8), (10, 8), (16, 8)):
        x, y = iso(u, 10, z)
        p.part(p.poly([(x - 1.5, y + 2), (x - 1.5, y - 2), (x, y - 3.5), (x + 1.5, y - 2), (x + 1.5, y + 2)]), "window", round_=1, edge=False, shine=True)
    for (v, z) in ((-8, 8), (0, 8), (6, 8)):
        x, y = iso(20, v, z)
        p.part(p.rect(x - 1, y - 2, x + 1, y + 2), "window", round_=1, edge=False)
    # Smoke from the hole, embers about it, fallen books and beams on the ground.
    sx, sy = iso(2, 6, 28)
    # Flames licking up out of the hole.
    for k, dx in enumerate((-8, -3, 2, 7)):
        hgt = 7 + (k % 2) * 4
        p.part(p.poly([(sx + dx - 2.5, sy + 2), (sx + dx + (k % 2) - 0.5, sy - hgt), (sx + dx + 2.5, sy + 2)]),
               fixed("c83a1a", "ff7a2a", "ffb040", "ffd870", "fff0b0"), round_=2, edge=False)
    # Smoke in loose puffs drifting off to the right, thinning as it rises.
    smoke_rnd = random.Random(5)
    for k in range(9):
        t = k / 8
        px = sx + 4 + t * 26 + smoke_rnd.uniform(-2, 2)
        py = sy - 14 - t * 30
        r = 2.4 + t * 3.2
        if k % 3 == 2:
            continue
        p.part(p.ellipse(px, py, r, r * 0.8), fixed("4a4650", "5e5a64", "76727c", "8e8a94", "a6a2ac"), round_=r, edge=False, bias=-0.15 * t)
    rnd = random.Random(8)
    for _ in range(9):
        p.dot(sx + rnd.uniform(-14, 14), sy - rnd.uniform(0, 30), "window", 4)
    for (u, v) in ((-28, 16), (24, 18), (26, -6)):
        x, y = iso(u, v)
        p.part(p.stroke([(x - 4, y), (x + 4, y - 2)], 1.6), "beam", round_=1)
    return p.finish()


def rift():
    p = Pic(W, H)
    slab(p, "rock_d", "rock_d", "rock_d")
    # A crag of jagged spires piled up the back of the slab, split by a cave mouth glowing violet; crystal clusters
    # growing about it and a still black pool.
    for (u, v, w, hgt, seed) in ((-20, -20, 14, 34, 1), (4, -24, 12, 40, 2), (-8, -8, 18, 26, 3), (18, -6, 10, 22, 4), (-24, 0, 9, 16, 5)):
        x, y = iso(u, v)
        rr = random.Random(seed)
        pts = [(x - w, y + 2)]
        steps = 5
        for k in range(1, steps):
            pts.append((x - w + 2 * w * k / steps + rr.uniform(-1.5, 1.5), y - hgt * (0.55 + 0.45 * math.sin(math.pi * k / steps)) - rr.uniform(0, 5)))
        pts.append((x + w, y + 2))
        p.part(p.poly(pts), "rock_m", round_=4, tex=0.25, seed=seed)
        p.line([pts[2], (pts[2][0] + 2, y)], "rock_m", 0)
    mx, my = iso(0, 8, 0)
    p.part(p.ellipse(mx, my - 8, 8, 10) & p.rect(mx - 9, my - 19, mx + 9, my), fixed("2a0a40", "4a1a78", "7a3ab0", "a870e0", "d0b0ff"), round_=6, edge=False)
    p.part(p.ellipse(mx, my - 6, 4, 6), fixed("6a3ab0", "9a6ae0", "c8a0ff", "e8d8ff", "ffffff"), round_=3, edge=False)
    rnd = random.Random(12)
    for k in range(6):
        u, v = rnd.uniform(-28, 28), rnd.uniform(6, 30)
        x, y = iso(u, v)
        if abs(x - mx) < 10 and abs(y - my) < 6:
            continue
        for j, (dx, scale) in enumerate(((0, 1.0), (-3.2, 0.6), (3, 0.7))):
            hgt = rnd.uniform(8, 14) * scale
            tilt = (-2.5 if dx < 0 else 2.5 if dx > 0 else 0) * scale
            p.part(p.poly([(x + dx - 2.2 * scale, y), (x + dx + tilt, y - hgt), (x + dx + 2.2 * scale, y)]),
                   "crystal_m" if (k + j) % 3 else "crystal_c", round_=2, shine=True)
    px_, py_ = iso(22, 22)
    p.part(p.ellipse(px_, py_, 9, 3.6), "night_m", flat=True)
    p.part(p.ellipse(px_ - 2, py_ - 1, 3, 1), "glow_v", round_=1, edge=False)
    return p.finish()


def pin():
    """Her mark on the map: the company's red pennant on a pole."""
    p = Pic(10, 16)
    p.part(p.rect(2, 1, 3, 15), "bark_m", round_=1)
    p.part(p.poly([(3.5, 1.5), (9.5, 3.5), (6.5, 5), (9.5, 7), (3.5, 8)]), "trim_m", round_=2)
    return p.finish()


MINIS = {"mini_thornwood": thornwood, "mini_gaol": gaol, "mini_library": library, "mini_rift": rift, "map_pin": pin}


def main():
    os.makedirs(OUT, exist_ok=True)
    arrs = []
    for name, make in MINIS.items():
        arr = make().rgba()
        write_png(os.path.join(OUT, name + ".png"), arr)
        arrs.append(arr)
    bg = np.array([28, 30, 24, 255], np.uint8)
    strip = np.tile(bg, (H + 8, (W + 8) * len(arrs), 1))
    for i, a in enumerate(arrs):
        h, w = a.shape[:2]
        region = strip[4:4 + h, i * (W + 8) + 4:i * (W + 8) + 4 + w]
        region[:] = np.where(a[..., 3:4] > 0, a, region)
    write_png(os.path.join(P, "ArtSource", "pixel", "previews", "map_minis.png"), np.repeat(np.repeat(strip, 3, 0), 3, 1))
    print("wrote", len(MINIS))


if __name__ == "__main__":
    main()
