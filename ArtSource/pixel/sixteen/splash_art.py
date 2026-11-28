# The splash screen's pictures (2026-11-28, the owner: "Make a new, better looking splash screen when the game starts"):
# a moonlit Thornwood night in layers the game slides and drifts apart (SplashScreen.cs), 200 x 400 pixels each, shown at
# whole screen pixels a pixel: the sky with its stars and the moon, the far hills, a band of mist, the forest, and the
# front: pines framing the sides and a crag where the Wild Arrow stands in silhouette drawing her bow, her red cape
# blowing, lit at the edge by the moon. And the title, WILD ARROW, in drawn letters, and the arrow that flies in with it.
# Writes Assets/_Project/Resources/UI/Splash/*.png and a preview, ArtSource/pixel/previews/splash.png.
# Run: python3 ArtSource/pixel/sixteen/splash_art.py   (plain Python and numpy)
import os, sys, math, random
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from item_kit import write_png  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(P, "Assets", "_Project", "Resources", "UI", "Splash")
W, H = 200, 400
HORIZON = 262


def rgb(h, a=255):
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)] + [a], np.uint8)


def layer(w=W, h=H):
    return np.zeros((h, w, 4), np.uint8)


Y, X = np.mgrid[0:H, 0:W]


def put(img, mask, col):
    img[mask] = col


def lerp(a, b, t):
    return (np.array(a, float) * (1 - t) + np.array(b, float) * t)


# --- The sky -------------------------------------------------------------------------------------------------------------
def sky():
    img = layer()
    stops = [(0, "070a1c"), (120, "141a3c"), (200, "2a2250"), (240, "4a2a4e"), (HORIZON, "7a3a3e"), (H, "7a3a3e")]
    for y in range(H):
        for (y0, c0), (y1, c1) in zip(stops, stops[1:]):
            if y0 <= y <= y1:
                t = (y - y0) / max(1, y1 - y0)
                # Banded in steps of four pixels, as a pixel sky is.
                t = math.floor(t * 6) / 6
                c = lerp(rgb(c0)[:3], rgb(c1)[:3], t)
                img[y, :, :3] = c
                img[y, :, 3] = 255
                break
    # Dither between the bands.
    for y in range(H):
        for x in range(W):
            if (x + y) % 2 == 0 and y % 20 in (0, 1) and y < HORIZON:
                img[y, x, :3] = np.clip(img[y, x, :3].astype(int) + 6, 0, 255)
    # The moon, its halo in rings.
    mx, my, r = 138, 82, 24
    d = np.sqrt((X - mx) ** 2 + (Y - my) ** 2)
    for rr, col in ((r + 22, "1e2448"), (r + 14, "262c56"), (r + 7, "34386a")):
        ring = (d < rr) & (img[..., 0] < 60)
        img[ring & ((X + Y) % 2 == 0)] = rgb(col)
        img[ring & (d < rr - 3)] = rgb(col)
    moon = d < r
    shade = np.clip(((X - mx) * 0.5 + (Y - my) * 0.6) / r, -1, 1)
    img[moon] = rgb("f2e8cc")
    img[moon & (shade > 0.25)] = rgb("dccfae")
    img[moon & (shade > 0.65)] = rgb("bcae90")
    for cx, cy, cr in ((130, 76, 4), (146, 90, 5), (142, 70, 2.5), (126, 92, 2.5), (151, 77, 2)):
        crater = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2) < cr
        img[crater & moon] = rgb("cbbf9e")
        img[crater & moon & (np.sqrt((X - cx - 1) ** 2 + (Y - cy - 1) ** 2) < cr - 1)] = rgb("b4a686")
    return img


def stars():
    """The stars on their own layer, so the game can twinkle them."""
    img = layer()
    rnd = random.Random(11)
    for k in range(90):
        x, y = rnd.randrange(W), rnd.randrange(0, 220)
        if (x - 138) ** 2 + (y - 82) ** 2 < 50 ** 2:
            continue
        bright = rnd.random()
        col = rgb("ffffff") if bright > 0.85 else rgb("c8d4ff") if bright > 0.5 else rgb("8a94c8")
        img[y, x] = col
        if bright > 0.93 and 1 <= x < W - 1 and 1 <= y:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                img[y + dy, x + dx] = rgb("8a94c8")
    return img


# --- The land -------------------------------------------------------------------------------------------------------------
def ridge(seed, base, amp, freq):
    rnd = random.Random(seed)
    ph = [rnd.random() * 6.28 for _ in range(3)]
    return [base - amp * (0.55 * math.sin(x * freq + ph[0]) + 0.3 * math.sin(x * freq * 2.3 + ph[1]) + 0.15 * math.sin(x * freq * 5.1 + ph[2]))
            for x in range(W)]


def pines(img, seed, line, height, spacing, col, rim=None, jitter=6):
    """A row of pine silhouettes standing on a line (one y a column)."""
    rnd = random.Random(seed)
    x = -spacing
    while x < W + spacing:
        hgt = height * rnd.uniform(0.7, 1.2)
        foot = line[max(0, min(W - 1, int(x)))]
        top = foot - hgt
        half = hgt * 0.32
        for y in range(int(top), int(foot) + 1):
            t = (y - top) / max(1, hgt)
            # Tiers: the width steps out in three tiers.
            tier = (t * 3) % 1
            w = half * (t * 0.85 + 0.15) * (0.75 + 0.25 * tier)
            for xx in range(int(x - w), int(x + w) + 1):
                if 0 <= xx < W and 0 <= y < H:
                    img[y, xx] = col
                    if rim is not None and xx >= x + w - 1 and y < foot - 2:
                        img[y, xx] = rim
        x += spacing + rnd.randint(-jitter, jitter)


def far():
    img = layer()
    line = ridge(3, 236, 14, 0.035)
    for x in range(W):
        img[int(line[x]):HORIZON + 20, x] = rgb("2e2648")
        img[int(line[x]), x] = rgb("4a3e6a")
    pines(img, 5, [l + 8 for l in line], 14, 7, rgb("261f3e"), jitter=3)
    return img


def mist():
    img = layer(W * 2, H)
    rnd = random.Random(7)
    for y in range(248, 282):
        for x in range(W * 2):
            t = 1 - abs(y - 264) / 18
            wave = 0.5 + 0.5 * math.sin(x * 0.045 + y * 0.3) * math.sin(x * 0.013)
            if t * wave > 0.35 + 0.15 * rnd.random():
                img[y, x] = rgb("8a7aa8", 110 if t * wave > 0.6 else 70)
    return img


def forest():
    img = layer()
    line = ridge(9, 292, 10, 0.05)
    for x in range(W):
        img[int(line[x]):, x] = rgb("15122a")
    pines(img, 13, line, 40, 11, rgb("1a1630"), rim=rgb("2c2448"), jitter=4)
    pines(img, 17, [l + 14 for l in line], 30, 9, rgb("120f22"), jitter=3)
    return img


def front():
    """Pines framing the sides, the crag, the archer and the ground before her."""
    img = layer()
    dark, rim = rgb("09070f"), rgb("221c34")
    # Framing pines, big and close.
    for cx, top, half in ((8, 150, 30), (-6, 210, 34), (196, 170, 28), (210, 120, 36)):
        for y in range(top, H):
            t = (y - top) / (H - top)
            tier = ((y - top) / 16) % 1
            w = half * (0.25 + 0.75 * min(1, t * 2.2)) * (0.7 + 0.3 * tier)
            for x in range(int(cx - w), int(cx + w) + 1):
                if 0 <= x < W:
                    img[y, x] = dark
            edge = int(cx - w) if cx > W / 2 else int(cx + w)
            if 0 <= edge < W:
                img[y, edge] = rim
    # The ground at the foot.
    gl = ridge(21, 360, 5, 0.06)
    for x in range(W):
        img[int(gl[x]):, x] = dark
    # The crag she stands on, rising at the right of the middle, lit along its top by the moon.
    crag = [(80, 400), (92, 372), (102, 346), (114, 328), (128, 322), (142, 324), (154, 334), (164, 352), (176, 376), (186, 400)]
    poly = np.zeros((H, W), bool)
    xs, ys = X + 0.5, Y + 0.5
    n = len(crag)
    for i in range(n):
        (ax, ay), (bx, by) = crag[i], crag[(i + 1) % n]
        if ay == by:
            continue
        poly ^= ((ay > ys) != (by > ys)) & (xs < ax + (ys - ay) * (bx - ax) / (by - ay))
    img[poly] = rgb("0e0b18")
    top_edge = poly & ~np.roll(poly, 1, axis=0)
    img[top_edge] = rgb("3a3456")
    img[top_edge & (X > 118)] = rgb("6a6088")
    archer(img, 128, 323)
    return img


def archer(img, fx, fy):
    """The Wild Arrow in silhouette on the crag (feet at fx, fy), about 54 pixels tall, drawing her bow up to the left
    toward the title: a solid figure, her red cape and ponytail blown out to the right, a thin edge of moonlight down
    the sides that face the moon (up and right)."""
    s = rgb("05040a")
    fig = np.zeros((H, W), bool)
    xs, ys = X + 0.5, Y + 0.5

    def capsule(x0, y0, x1, y1, r0, r1=None):
        r1 = r0 if r1 is None else r1
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy or 1e-6
        t = np.clip(((xs - x0) * dx + (ys - y0) * dy) / L2, 0, 1)
        r = r0 + (r1 - r0) * t
        return (xs - (x0 + t * dx)) ** 2 + (ys - (y0 + t * dy)) ** 2 <= r * r

    def ell(cx, cy, rx, ry):
        return ((xs - cx) / rx) ** 2 + ((ys - cy) / ry) ** 2 <= 1

    # The cape, behind: from the shoulders out to the right, its hem fluttering.
    cape = np.zeros((H, W), bool)
    for y in range(fy - 44, fy - 10):
        t = (y - (fy - 44)) / 34
        x0 = fx + 1
        x1 = fx + 5 + t * 17 + 2.5 * math.sin(y * 0.55)
        cape[y, int(x0):int(x1)] = True
    img[cape] = rgb("5a0e14")
    img[cape & ((X + Y // 2) % 6 == 0)] = rgb("7a161c")
    edge = cape & ~np.roll(cape, -1, axis=1)
    img[edge] = rgb("c8302e")
    img[cape & ~np.roll(cape, 1, axis=0)] = rgb("a8242a")
    # Legs in a wide stance, hips, the body leaning back a little, the head.
    fig |= capsule(fx - 1, fy - 22, fx - 8, fy - 1, 2.4, 2)
    fig |= capsule(fx + 2, fy - 22, fx + 7, fy - 1, 2.4, 2)
    fig |= ell(fx + 0.5, fy - 23, 4.5, 3)
    fig |= capsule(fx + 1, fy - 24, fx, fy - 40, 4, 4.6)
    fig |= ell(fx - 0.5, fy - 47, 3.8, 4.6)
    # The ponytail blown back.
    fig |= capsule(fx + 2, fy - 50, fx + 11, fy - 46, 1.6, 1)
    # The bow arm out to the upper left; the drawing arm bent back to her cheek.
    hx, hy = fx - 19, fy - 47
    fig |= capsule(fx - 1, fy - 40, hx, hy, 1.8, 1.5)
    fig |= capsule(fx + 1, fy - 40, fx + 5, fy - 44, 1.8, 1.6)
    fig |= capsule(fx + 5, fy - 44, fx - 2, fy - 46, 1.6, 1.4)
    # The bow: a deep arc through her hand, bulging away from her.
    bow = np.zeros((H, W), bool)
    for k in range(60):
        u = -1 + k / 29.5
        bx = hx - 4 * (1 - u * u) + 3 * u
        by = hy + 15 * u
        bow |= capsule(bx, by, bx, by, 1.1 if abs(u) > 0.6 else 1.4)
    fig |= bow
    # The feet: boots.
    fig |= ell(fx - 9, fy - 0.5, 2.6, 1.3)
    fig |= ell(fx + 8, fy - 0.5, 2.6, 1.3)
    img[fig] = s
    # The string, thin and pale, from the tips to her drawing hand; the arrow nocked along it.
    top = (hx + 3 * -1, hy - 15)
    bot = (hx + 3, hy + 15)
    cheek = (fx - 2, fy - 46)
    for p0 in (top, bot):
        for k in range(40):
            x = p0[0] + (cheek[0] - p0[0]) * k / 39
            y = p0[1] + (cheek[1] - p0[1]) * k / 39
            if not fig[int(y), int(x)]:
                img[int(y), int(x)] = rgb("6a6280")
    for k in range(30):
        x = cheek[0] + (hx - 9 - cheek[0]) * k / 29
        y = cheek[1] + (hy - 3 - cheek[1]) * k / 29
        img[int(round(y)), int(round(x))] = s
    img[int(hy - 3), int(hx - 10)] = rgb("c8c0a8")
    img[int(hy - 4), int(hx - 10)] = rgb("8a8478")
    # Moonlight: a pixel of pale light on every figure pixel whose right or upper neighbour is open sky.
    right = fig & ~np.roll(fig, -1, axis=1) & ~cape
    up = fig & ~np.roll(fig, 1, axis=0)
    img[right & (Y < fy - 2)] = rgb("8c84a0")
    img[up & right] = rgb("d8ccb0")
    img[up & (X > fx - 4) & (X < fx + 4)] = rgb("b0a690")


# --- The title and the arrow ----------------------------------------------------------------------------------------------
GLYPHS = {
    "W": ["X...X", "X...X", "X...X", "X.X.X", "X.X.X", "XX.XX", "X...X"],
    "I": ["XXX", ".X.", ".X.", ".X.", ".X.", ".X.", "XXX"],
    "L": ["X...", "X...", "X...", "X...", "X...", "X...", "XXXX"],
    "D": ["XXX.", "X..X", "X..X", "X..X", "X..X", "X..X", "XXX."],
    "A": [".XX.", "X..X", "X..X", "XXXX", "X..X", "X..X", "X..X"],
    "R": ["XXX.", "X..X", "X..X", "XXX.", "X.X.", "X..X", "X..X"],
    "O": [".XX.", "X..X", "X..X", "X..X", "X..X", "X..X", ".XX."],
}


def logo():
    """WILD ARROW in drawn letters three pixels a stroke: gold from light at the top to deep amber at the foot, a light
    edge at the top left of each stroke, a dark outline and a drop shadow below."""
    unit = 3
    word = "WILD ARROW"
    width = sum((len(GLYPHS[c][0]) if c != " " else 2) * unit + unit for c in word) + 6
    height = 7 * unit + 8
    mask = np.zeros((height, width), bool)
    x = 3
    for c in word:
        if c == " ":
            x += 3 * unit
            continue
        g = GLYPHS[c]
        for gy, row in enumerate(g):
            for gx, ch in enumerate(row):
                if ch == "X":
                    mask[3 + gy * unit:3 + (gy + 1) * unit, x + gx * unit:x + (gx + 1) * unit] = True
        x += len(g[0]) * unit + unit
    img = np.zeros((height, width, 4), np.uint8)
    ramp = [rgb("6a3a10"), rgb("a8641a"), rgb("d8962a"), rgb("f2c24a"), rgb("fff0a0")]
    ys = np.nonzero(mask)[0]
    y0, y1 = ys.min(), ys.max()
    for y in range(height):
        for xx in range(width):
            if mask[y, xx]:
                t = (y - y0) / max(1, y1 - y0)
                k = 4 if t < 0.12 else 3 if t < 0.4 else 2 if t < 0.7 else 1
                if not mask[y - 1, xx] or not mask[y, xx - 1]:
                    k = min(4, k + 1)
                if not mask[min(height - 1, y + 1), xx]:
                    k = 0
                img[y, xx] = ramp[k]
    # Shadow, then outline.
    shadow = np.zeros_like(mask)
    shadow[2:, 1:] = mask[:-2, :-1]
    out = np.zeros_like(mask)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        out |= np.roll(np.roll(mask, dy, 0), dx, 1)
    img[shadow & ~mask & ~out] = rgb("1a0a08", 200)
    img[out & ~mask] = rgb("1c0e0a")
    return img


def arrow():
    """The arrow that flies in with the title: a shaft with a steel head, red fletching, a light streak behind."""
    img = np.zeros((7, 44, 4), np.uint8)
    for x in range(0, 14):
        img[3, x] = rgb("fff0a0", int(40 + 150 * x / 14))
    for x in range(10, 38):
        img[3, x] = rgb("c8965a")
        img[2, x] = rgb("e8b874") if x % 3 else rgb("c8965a")
    for k, (x, y) in enumerate(((38, 3), (39, 2), (39, 4), (40, 3), (41, 3), (40, 1), (40, 5), (42, 3))):
        img[y, x] = rgb("e4e9f0") if k < 3 else rgb("a9b3c0")
    for x in range(10, 16):
        img[1 + (x % 2), x] = rgb("c8322a")
        img[5 - (x % 2), x] = rgb("8a1a14")
        img[0, x] = rgb("f0604a")
        img[6, x] = rgb("7a1a14")
    return img


def main():
    os.makedirs(OUT, exist_ok=True)
    pieces = {"sky": sky(), "stars": stars(), "far": far(), "mist": mist(), "forest": forest(), "front": front(), "logo": logo(), "arrow": arrow()}
    for name, img in pieces.items():
        write_png(os.path.join(OUT, name + ".png"), img)
    # A preview: the layers stacked as the game shows them, with the title over the moon's sky.
    comp = pieces["sky"].astype(float)
    for name in ("stars", "far", "mist", "forest", "front"):
        top = pieces[name][:, :W].astype(float)
        a = top[..., 3:4] / 255.0
        comp[..., :3] = comp[..., :3] * (1 - a) + top[..., :3] * a
    lg = pieces["logo"].astype(float)
    h, w = lg.shape[:2]
    ox, oy = (W - w) // 2, 150
    a = lg[..., 3:4] / 255.0
    comp[oy:oy + h, ox:ox + w, :3] = comp[oy:oy + h, ox:ox + w, :3] * (1 - a) + lg[..., :3] * a
    prev = np.repeat(np.repeat(comp.astype(np.uint8), 3, 0), 3, 1)
    prev[..., 3] = 255
    write_png(os.path.join(P, "ArtSource", "pixel", "previews", "splash.png"), prev)
    print("wrote", list(pieces), "logo", pieces["logo"].shape[1], "x", pieces["logo"].shape[0])


if __name__ == "__main__":
    main()
