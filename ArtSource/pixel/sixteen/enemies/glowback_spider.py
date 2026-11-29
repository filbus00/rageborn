# The Glowback Spider (2026-11-07): the Spider kind's swarm, violet with a glowing yellow abdomen and red eyes. Touched up
# 2026-11-29 (the owner: "just make the old sprites a bit better"): the same 16-pixel grids, with a highlight and a shadow on
# the glowing abdomen, light and shade on the violet body, legs with their knees up, pale fangs, and a back view of its own.
# The abdomen dark violet with its glow on its back (2026-11-29, the owner: the spider's back should "not be a color
# similiar to its front"): from the front a dark dome over the violet head and red eyes; from behind and the sides bright
# yellow markings down it.
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import kit
E = "................"
FRONT = [E, E, E, E, E, E, E,
         "......KKKK......",
         ".....KdvvdK.....",
         "..K.KdvyyvdK.K..",
         ".KwKKddvvddKKdK.",
         "Kw.KwKKKKKKdK.dK",
         "K.KwwvvvvvvddK.K",
         ".KwKvEvwwvEvKdK.",
         "Kw.KKvvvvvdKK.dK",
         "K..K.KFKKFK.K..K"]
SIDE = [E, E, E, E, E, E, E, E,
        "..KKKK..........",
        ".KoyydK.........",
        "KyoyyddKKKKK....",
        "KyyddddKwwvvK...",
        ".KddddKwvvvEvKF.",
        "..KKKKwKwKdKdK..",
        ".KwK.KwK.KdKdK..",
        "Kw..Kw..Kd..Kd.."]
BACK = [E, E, E, E, E, E, E,
        "......KKKK......",
        ".K..KKvvvvKK..K.",
        "KwK.KwvvvvdK.KdK",
        ".KwKKKKKKKKKKdK.",
        "Kw.KdoyddyodK.dK",
        "K.KddyoyyoyddK.K",
        ".KwKdyyddyydKdK.",
        "Kw.KKdyyyydKK.dK",
        "K..K.KKKKKK.K..K"]
kit.Character("glowback_spider", {"s": FRONT, "se": SIDE, "e": SIDE, "ne": SIDE, "n": BACK},
              {"y": "ffd84a", "Y": "c08a1a", "o": "fff2a0", "v": "7a46b0", "w": "a070d8", "d": "4a2a78", "E": "ff3b30", "F": "f0e6d0"},
              role="swarm", timing={"run": (0.36, 3.4)}).build()
