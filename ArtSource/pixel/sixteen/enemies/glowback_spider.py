# The Glowback Spider (2026-11-07): the Spider kind's swarm, violet with a glowing yellow abdomen and red eyes. Redrawn
# 2026-11-28 (the owner: "rework the spider eggs and the spiders. they look bad") from shapes by spider_shape.py: a
# rounded violet head with a cluster of red eyes and pale fangs, a swollen abdomen glowing amber to yellow with dark
# chevrons down its back and a bright core, eight jointed legs rising to lit knees.
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
import spider_shape as sp

W, H = 30, 17


def marking(g, cx, cy, rx, ry):
    # Dark chevrons down the glowing back, a bright core where it glows most.
    for k in range(3):
        y = cy - ry * 0.45 + k * ry * 0.45
        for dx in range(-3, 4):
            sp.put(g, cx + dx * rx / 6.5, y + abs(dx) * 0.45, "v" if abs(dx) < 3 else "d")
    sp.put(g, cx - rx * 0.35, cy - ry * 0.35, "o")
    sp.put(g, cx - rx * 0.35 + 1, cy - ry * 0.35, "o")


V = sp.views(1.0, marking, W, H)
kit.Character("glowback_spider", V,
              {"d": "3a1f62", "v": "6a3aa0", "w": "a070d8", "a": "c0781a", "A": "ffcc3a", "o": "fff6c0",
               "l": "3e2068", "L": "7048b0", "j": "b896e8", "E": "ff3b30", "F": "f0e6d0"},
              role="swarm", timing={"run": (0.36, 3.4)}).build()
