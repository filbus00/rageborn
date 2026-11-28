# The Brood Mother (2026-11-07): the Brood Mother's fight (depth 12), a huge plum spider with a glowing magenta hourglass
# on her abdomen, a crown of red eyes and fangs, long banded legs. Redrawn 2026-11-28 (the owner: "rework the spider eggs
# and the spiders") from shapes by spider_shape.py at 1.4 times the Glowback's size, at her VisualScale (1.5) so the game
# does not stretch her.
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
import spider_shape as sp

W, H = 40, 24
S = 1.4


def marking(g, cx, cy, rx, ry):
    # A glowing hourglass on her back, bright at its waist; pale bands across the abdomen's rim.
    for dy in range(-4, 5):
        half = abs(dy) * 0.55 + 0.6
        for dx in range(-int(half), int(half) + 1):
            sp.put(g, cx + dx, cy + dy * ry / 6.5, "M" if abs(dy) <= 1 and dx == 0 else "m")
    for k in (-1, 1):
        for dx in range(-6, 7):
            if abs(dx) > 2:
                sp.put(g, cx + dx * rx / 7.5, cy + k * ry * 0.72, "A")


V = sp.views(S, marking, W, H)
kit.Character("brood_mother", V,
              {"d": "2e1432", "v": "5a2a5e", "w": "8a4e90", "a": "3e1a44", "A": "6e3a74", "m": "ff3ab0", "M": "ffd0f0",
               "l": "4a2250", "L": "7a4282", "j": "c890cc", "E": "ff3b30", "F": "fff2e0"},
              role="melee", baked_scale=1.5, step_rows=8, margin=(6, 8, 6, 2), death_split=14,
              timing={"run": (0.4, 3.0)}).build()
