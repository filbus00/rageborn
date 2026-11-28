# Spiders drawn from shapes (2026-11-28, the owner: "rework the spider eggs and the spiders. they look bad"): a shared
# drawing of a spider in the kit's five views, from rounded parts rasterised into the kit's letter grid: an abdomen and a
# head (cephalothorax), each shaded from the top left in three tones; eight legs of three segments each, rising to a
# knee above the body and down to a foot on the ground, the far ones darker; a cluster of eyes and two fangs at the
# front; the abdomen's own markings (a glow, an hourglass); and a dark outline round it all. Used by glowback_spider.py
# and brood_mother.py.
import math

# Letters: K outline, d/v/w the body from shade to light, a/A the abdomen's own two tones under its marking,
# l/L the legs (dark, lit), j a knee, E eyes, F fangs, and the marking's m (glow), M (bright), o (core).


def blank(w, h):
    return [["."] * w for _ in range(h)]


def put(g, x, y, c):
    x, y = int(round(x)), int(round(y))
    if 0 <= y < len(g) and 0 <= x < len(g[0]):
        g[y][x] = c


def ellipse(g, cx, cy, rx, ry, tones, light=(-0.65, -0.75)):
    """A shaded ellipse: tones (shade, mid, light) by how it faces a light from the top left."""
    h, w = len(g), len(g[0])
    for y in range(h):
        for x in range(w):
            dx, dy = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
            d = dx * dx + dy * dy
            if d <= 1.0:
                lit = -(dx * light[0] + dy * light[1]) + (1 - d) * 0.4
                g[y][x] = tones[2] if lit > 0.55 else tones[1] if lit > -0.25 else tones[0]


def line(g, x0, y0, x1, y1, c, thick=1):
    n = int(max(abs(x1 - x0), abs(y1 - y0), 1) * 2)
    for k in range(n + 1):
        x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
        for t in range(thick):
            put(g, x + (t if abs(x1 - x0) < abs(y1 - y0) else 0), y + (t if abs(x1 - x0) >= abs(y1 - y0) else 0), c)


def leg(g, ax, ay, kx, ky, fx, fy, far=False, thick=1):
    """A leg from its root on the body, up to its knee, down to its foot."""
    lit, dark = ("l", "l") if far else ("L", "l")
    line(g, ax, ay, kx, ky, lit, thick)
    line(g, kx, ky, fx, fy, dark, thick)
    put(g, kx, ky, "j" if not far else "l")


def outline(g):
    h, w = len(g), len(g[0])
    out = [row[:] for row in g]
    for y in range(h):
        for x in range(w):
            if g[y][x] != ".":
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                xx, yy = x + dx, y + dy
                # Only the body takes an outline: the legs are bare lines, so the eight of them stay apart.
                if 0 <= xx < w and 0 <= yy < h and g[yy][xx] not in (".", "K", "l", "L", "j"):
                    out[y][x] = "K"
                    break
    return ["".join(r) for r in out]


def view(kind, s, marking, w, h):
    """One view (s, se, e, ne, n) at scale s (1 a small spider) on a w x h grid; marking(g, cx, cy, rx, ry) draws the
    abdomen's markings."""
    g = blank(w, h)
    ground = h - 1.5
    cx = w / 2
    T = max(1, int(round(s)))
    body = ("d", "v", "w")
    abd = ("a", "A", "A")
    if kind == "s":
        # Facing her: the abdomen rising behind the head, the legs spread both ways.
        ab = (cx, h * 0.38, 6.2 * s, 4.6 * s)
        ce = (cx, h * 0.62, 4.6 * s, 3.2 * s)
        for side in (-1, 1):
            for k in range(4):
                ax = cx + side * 3.0 * s
                ay = ce[1] - 1.0 * s + k * 0.7 * s
                kx = cx + side * (5.0 + k * 2.4) * s
                ky = ce[1] - (6.0 - k * 1.5) * s
                fx = cx + side * (6.0 + k * 2.9) * s
                leg(g, ax, ay, kx, ky, min(w - 1.5, max(0.5, fx)), ground - (3 - k) * 0.6 * s, far=k in (0, 3), thick=T)
        ellipse(g, *ab, abd)
        marking(g, *ab)
        ellipse(g, *ce, body)
        ey = ce[1] - 0.4 * s
        for dx in (-1.6, 1.6):
            put(g, cx + dx * s - 0.5, ey, "E")
        for dx in (-2.6, -0.6, 0.6, 2.6):
            put(g, cx + dx * s - 0.5, ey - 1.2 * s, "E")
        for dx in (-1, 1):
            put(g, cx + dx * 0.9 * s - 0.5, ce[1] + 2.4 * s, "F")
            if s > 1.2:
                put(g, cx + dx * 0.9 * s - 0.5, ce[1] + 3.2 * s, "F")
    elif kind == "e":
        # Side on, facing right: the abdomen behind (left), the head before (right), the near legs over the body.
        ab = (cx - 4.2 * s, h * 0.52, 6.4 * s, 4.8 * s)
        ce = (cx + 4.6 * s, h * 0.62, 4.0 * s, 3.0 * s)
        for k in range(4):
            ax = ce[0] - 2.0 * s + k * 1.2 * s
            leg(g, ax, ce[1] - 0.5 * s, ax - 6.0 * s + k * 4.2 * s, ce[1] - 6.0 * s + abs(k - 1.5) * 0.8 * s,
                ax - 8.0 * s + k * 5.6 * s, ground - 1, far=True, thick=T)
        ellipse(g, *ab, abd)
        marking(g, *ab)
        ellipse(g, *ce, body)
        for k in range(4):
            ax = ce[0] - 2.4 * s + k * 1.3 * s
            leg(g, ax, ce[1] + 0.8 * s, ax - 4.5 * s + k * 3.6 * s, ce[1] - 4.0 * s + abs(k - 1.5) * 0.8 * s,
                ax - 6.5 * s + k * 5.0 * s, ground, thick=T)
        put(g, ce[0] + 3.0 * s, ce[1] - 0.8 * s, "E")
        put(g, ce[0] + 2.2 * s, ce[1] - 1.8 * s, "E")
        put(g, ce[0] + 3.4 * s, ce[1] + 1.6 * s, "F")
    elif kind == "se":
        ab = (cx - 3.0 * s, h * 0.42, 6.0 * s, 4.6 * s)
        ce = (cx + 2.6 * s, h * 0.64, 4.4 * s, 3.1 * s)
        for side in (-1, 1):
            for k in range(4):
                ax = ce[0] + side * 2.6 * s
                ay = ce[1] - 1.0 * s + k * 0.8 * s
                kx = ce[0] + side * (4.4 + k * 2.2) * s + (k - 1.5) * 1.2 * s
                ky = ce[1] - (5.6 - k * 1.3) * s
                fx = ce[0] + side * (5.4 + k * 2.6) * s + (k - 1.5) * 1.8 * s
                leg(g, ax, ay, kx, ky, min(w - 1.5, max(0.5, fx)), ground, far=side < 0, thick=T)
        ellipse(g, *ab, abd)
        marking(g, *ab)
        ellipse(g, *ce, body)
        for dx, dy in ((1.0, -0.2), (2.8, 0.2), (0.4, -1.4), (2.2, -1.2)):
            put(g, ce[0] + dx * s - 0.5, ce[1] + dy * s, "E")
        put(g, ce[0] + 1.4 * s, ce[1] + 2.6 * s, "F")
        put(g, ce[0] + 3.0 * s, ce[1] + 2.2 * s, "F")
    elif kind == "ne":
        ab = (cx - 2.4 * s, h * 0.58, 6.4 * s, 4.8 * s)
        ce = (cx + 3.0 * s, h * 0.40, 3.8 * s, 2.8 * s)
        for side in (-1, 1):
            for k in range(4):
                ax = ce[0] + side * 2.2 * s
                ay = ce[1] + k * 0.8 * s
                kx = ce[0] + side * (4.4 + k * 2.2) * s - (k - 1.5) * 1.0 * s
                ky = ce[1] - (4.0 - k * 1.2) * s
                fx = ce[0] + side * (5.4 + k * 2.6) * s - (k - 1.5) * 1.4 * s
                leg(g, ax, ay, kx, ky, min(w - 1.5, max(0.5, fx)), ground, far=side > 0, thick=T)
        ellipse(g, *ce, body)
        ellipse(g, *ab, abd)
        marking(g, *ab)
    else:  # "n": from behind, the abdomen nearest and largest, the head beyond it.
        ab = (cx, h * 0.6, 6.8 * s, 5.0 * s)
        ce = (cx, h * 0.3, 4.2 * s, 2.8 * s)
        for side in (-1, 1):
            for k in range(4):
                ax = cx + side * 3.0 * s
                ay = ce[1] + 0.5 * s + k * 0.9 * s
                kx = cx + side * (5.0 + k * 2.4) * s
                ky = ce[1] - (3.6 - k * 1.4) * s
                fx = cx + side * (6.0 + k * 2.9) * s
                leg(g, ax, ay, kx, ky, min(w - 1.5, max(0.5, fx)), ground, far=k in (0, 3), thick=T)
        ellipse(g, *ce, body)
        ellipse(g, *ab, abd)
        marking(g, *ab)
    return outline(g)


def views(s, marking, w, h):
    return {k: view(k, s, marking, w, h) for k in ("s", "se", "e", "ne", "n")}
