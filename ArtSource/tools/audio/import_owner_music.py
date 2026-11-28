# The owner's own music, cut into seamless loops and written where the game loads its tracks
# (Resources/Audio/Music/<track>.wav):
# - dungeon (2026-10-18: "check the latest mp3 in the downloads folder, add is music in the dungeon. Try and make it loop
#   seamlessly"): "Liturgy of the Deep", a quiet build-up (to about 25 s), then a 64.0 s section played twice, ending in
#   a fade at about 113 s. The loop is one pass of that section, cut at 44.0 s where its two passes match best.
# - dungeon since 2026-11-03, every level a forest: "Beneath the Bramble Gate", an 84.0 s loop from 51.25 s.
# - town, the company's menu since 2026-11-03: "Cold Stone Prayer", a 90.0 s loop from 35.5 s.
# - town (2026-10-19: "check the laste mp3 in downloads, make it the new town music. Make it loop seamlessly"): "Buried
#   Sanctum", phrases of 12.8 s, a quiet opening (to about 10 s) and a fade from about 113 s. The loop is the 89.6 s
#   (seven phrases) from 17.5 s, where the music 89.6 s later matches best.
# Each loop is a whole number of phrases (so the beat runs on through the seam), found by correlating the waveform one
# loop apart, and its first 1.5 s crossfaded with what follows the cut, so the end runs into the start with no jump.
# Levelled to the old generated loop's loudness, never above -1 dB. Needs numpy; decodes with macOS afconvert.
# make_music.py no longer writes these tracks.
#   python3 ArtSource/tools/audio/import_owner_music.py
import os, subprocess, tempfile, wave
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
MUSIC = os.path.join(ROOT, "Assets", "_Project", "Resources", "Audio", "Music")
RATE = 44100
CROSSFADE = 1.5    # seconds

# Source in ArtSource/audio/owner, the game's track, where the loop starts and how long it is (seconds), and its
# loudness (RMS dB, about the generated loop's it replaces).
TRACKS = [
    # The forest's music since 2026-11-03 (the owner: "change the forest music for the latest mp3 in downloads"): "Beneath
    # the Bramble Gate", 181 s; the music matches itself 84.0 s later best from 51.25 s (0.69 against 0.66 at 49 s).
    # "Liturgy of the Deep" (44.0, 64.0) was the dungeon's before; its source stays in ArtSource/audio/owner.
    ("Beneath the Bramble Gate.mp3", "dungeon", 51.25, 84.0, -15.0),
    # The company's menu since 2026-11-03 (the owner: "Make the menu play Cold stone prayer in downloads"; the menu
    # plays the hub's "town" track): "Cold Stone Prayer", 178.7 s; the music matches itself 90.0 s later best from
    # 35.5 s (0.94 on the loudness, 50 ms frames). "Buried Sanctum" (17.5, 89.6) was the town's; its source stays.
    ("Cold Stone Prayer.mp3", "town", 35.5, 90.0, -15.0),
    # The Thornwood's music since 2026-11-26 (the owner: "check downloads, add that as the song for thornwood"): a chiptune
    # of 140 s (inono777-chiptune-but-461573.mp3), ending at 135 s; its loudness matches itself 43.84 s later best from
    # 39.15 s (0.90 on the 50 ms frames), a whole number of bars at about 87.6 beats a minute. The other levels keep
    # "dungeon".
    ("Thornwood chiptune.mp3", "thornwood", 39.15, 43.8435, -15.0),
]


def decode(path):
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "x.wav")
        subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@%d" % RATE, path, out], check=True)
        with wave.open(out, "rb") as w:
            data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
            return data.reshape(-1, w.getnchannels())


def make(source, track, start_seconds, length_seconds, loudness):
    x = decode(os.path.join(ROOT, "ArtSource", "audio", "owner", source))
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    period, start, fade = int(round(length_seconds * RATE)), int(round(start_seconds * RATE)), int(CROSSFADE * RATE)
    loop = x[start:start + period].copy()
    # The loop's start, faded in under the same moment one loop later fading out (equal power): the sample after the
    # loop's last is then that later pass's own next sample.
    t = np.linspace(0.0, 1.0, fade)[:, None]
    loop[:fade] = loop[:fade] * np.sin(t * np.pi / 2) + x[start + period:start + period + fade] * np.cos(t * np.pi / 2)
    loop *= 10 ** (loudness / 20) / np.sqrt((loop ** 2).mean())
    peak = np.abs(loop).max()
    if peak > 10 ** (-1 / 20):
        loop *= 10 ** (-1 / 20) / peak
    out = os.path.join(MUSIC, track + ".wav")
    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((loop * 32767).round().astype("<i2").tobytes())
    jump = np.abs(loop[-1] - loop[0]).max()
    print("wrote %s: %.2f s, step across the seam %.4f, peak %.1f dB" % (out, len(loop) / RATE, jump, 20 * np.log10(np.abs(loop).max())))


import sys
for row in TRACKS:
    # Only the named tracks when given (python3 import_owner_music.py thornwood), else all.
    if len(sys.argv) > 1 and row[1] not in sys.argv[1:]:
        continue
    make(*row)
