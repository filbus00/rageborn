# The game's chiptune music (2026-11-29, the owner: "can you make chiptune music? if yes, make tracks for all parts of
# the game"). Composed here and played on NES-style voices in numpy, written as seamless looping WAVs to
# Assets/_Project/Resources/Audio/Music/<track>.wav, which MusicDirector plays by place (MusicRules):
#   menu       the company's menu and the splash: "The Wild Arrow Company", D minor, 96 a minute, a heroic theme
#   town       the camp: "Embers at the Camp", G major in 6/8, a lilting fireside tune over picked chords
#   thornwood  the forest contract: "Into the Thornwood", A minor, 140 a minute, a running adventure
#   gaol       the Iron Gaol: "Iron and Chain", E minor, 108 a minute, a grim march with clanking iron
#   library    the Burnt Library: "Ash and Vellum", C minor, 92 a minute, harpsichord-like broken chords, embers crackling
#   rift       the Rift Caves: "The Hollow Below", B minor, 116 a minute, echoing, detuned, dripping
#   boss       every boss fight: "Teeth of the Hunt", D minor, 164 a minute, driving
# Voices: two pulse waves (12.5, 25 and 50 percent duty, band-limited with polyBLEP), a 4-bit stepped triangle (the
# bass, kicks and toms) and an LFSR noise channel (long and short, metallic, modes); envelopes step at 60 a second in 16
# volume levels like the old consoles. A touch of stereo, echo on the lead and a little room; all of it circular, so the
# loop point cannot be heard. 44.1 kHz, 16-bit stereo. Plain Python with numpy:
#   python3 ArtSource/tools/audio/make_chiptune.py [tracks]          (all tracks when none are named)
#   PREVIEW=<dir> python3 ... also writes .m4a copies there to listen to.
# The owner's own songs (import_owner_music.py) write the same names; their sources stay in ArtSource/audio/owner.
import os, re, subprocess, sys, wave
import numpy as np

RATE = 44100
FRAME = 1.0 / 60.0
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
OUT = os.path.join(ROOT, "Assets", "_Project", "Resources", "Audio", "Music")

NOTE_RE = re.compile(r"^([a-g])(#|b)?(-?\d)$")
PCS = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}


def midi_of(name):
    m = NOTE_RE.match(name)
    if not m:
        raise ValueError("bad note " + name)
    pc = PCS[m.group(1)] + {"#": 1, "b": -1, None: 0}[m.group(2)]
    return 12 * (int(m.group(3)) + 1) + pc


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12.0)


# ------------------------------------------------------------------ voices

def poly_blep(t, dt):
    """The polyBLEP correction for a step at phase 0, for phases t (0..1) moving dt a sample."""
    out = np.zeros_like(t)
    a = t < dt
    x = t[a] / dt[a]
    out[a] = x + x - x * x - 1.0
    b = t > 1.0 - dt
    x = (t[b] - 1.0) / dt[b]
    out[b] = x * x + x + x + 1.0
    return out


def pulse(freqs, duty):
    """A band-limited pulse wave for a frequency per sample."""
    dt = freqs / RATE
    phase = np.cumsum(dt) % 1.0
    y = np.where(phase < duty, 1.0, -1.0)
    y += poly_blep(phase, dt)
    y -= poly_blep((phase - duty) % 1.0, dt)
    return y - (2 * duty - 1)  # centred


def triangle(freqs):
    """The consoles' triangle: 32 steps a cycle, 16 levels."""
    phase = np.cumsum(freqs / RATE) % 1.0
    step = np.floor(phase * 32)
    level = np.where(step < 16, 15 - step, step - 16)
    return level / 7.5 - 1.0


def lfsr(short):
    """One period of the noise channel's shift register: 32767 values, or 93 in the metallic short mode."""
    reg, tap = 1, 6 if short else 1
    out = []
    for _ in range(93 if short else 32767):
        bit = (reg ^ (reg >> tap)) & 1
        reg = (reg >> 1) | (bit << 14)
        out.append(1.0 if reg & 1 else -1.0)
    return np.array(out)


LONG_NOISE = lfsr(False)
SHORT_NOISE = lfsr(True)


def noise(seconds, rate, short=False, sweep=None):
    """The noise channel clocked at a rate (Hz), the rate optionally swept to another."""
    n = int(seconds * RATE)
    rates = np.full(n, float(rate)) if sweep is None else np.geomspace(rate, sweep, n)
    idx = np.floor(np.cumsum(rates / RATE)).astype(np.int64)
    seq = SHORT_NOISE if short else LONG_NOISE
    return seq[idx % len(seq)]


def stepped(env):
    """Holds an envelope in 1/60 s frames and 16 levels, like the consoles' volume registers."""
    n = len(env)
    frame = max(1, int(FRAME * RATE))
    idx = (np.arange(n) // frame) * frame
    return np.round(env[np.minimum(idx, n - 1)] * 15) / 15


def envelope(seconds, decay=0.3, sustain=0.6, release=0.05, attack=0.0, held=None):
    """Instant (or short) attack, a fall to the sustain, a release after the note's held length."""
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    held = seconds - release if held is None else held
    env = sustain + (1 - sustain) * np.exp(-t / max(decay, 1e-4))
    if attack > 0:
        env *= np.minimum(1, t / attack)
    env *= np.clip(1 - (t - held) / max(release, 1e-4), 0, 1)
    return stepped(env)


# ------------------------------------------------------------------ music notation

def parse_seq(text, bar_steps, name="seq"):
    """'a4:4 c5 e5:2 r:2 _:4 | ...' into (step, length, midi) notes: a length carries on to the next token, r rests,
    _ ties onto the last note. Bars between | must each be bar_steps long (checked, it catches slips)."""
    notes, pos, length, bar, bar_start = [], 0, 4, 1, 0
    for tok in text.split():
        if tok == "|":
            if pos - bar_start != bar_steps:
                raise ValueError(f"{name}: bar {bar} is {pos - bar_start} steps, not {bar_steps}")
            bar += 1
            bar_start = pos
            continue
        head, _, tail = tok.partition(":")
        if tail:
            length = int(tail)
        if head == "r":
            pass
        elif head == "_":
            s, l, m = notes[-1]
            notes[-1] = (s, l + length, m)
        else:
            notes.append((pos, length, midi_of(head)))
        pos += length
    if pos - bar_start not in (0, bar_steps):
        raise ValueError(f"{name}: last bar {bar} is {pos - bar_start} steps, not {bar_steps}")
    return notes, pos


CHORD_RE = re.compile(r"^([A-G])(#|b)?(.*)$")
QUALITY = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "maj7": (0, 4, 7, 11),
           "dim": (0, 3, 6), "sus4": (0, 5, 7), "sus2": (0, 2, 7), "5": (0, 7), "aug": (0, 4, 8), "m7b5": (0, 3, 6, 10)}


def chord(name):
    m = CHORD_RE.match(name)
    pc = PCS[m.group(1).lower()] + {"#": 1, "b": -1, None: 0}[m.group(2)]
    return pc % 12, QUALITY[m.group(3)]


def near(pc, low):
    """The pitch of a pitch class at or just above a low MIDI note."""
    return low + (pc - low) % 12


# ------------------------------------------------------------------ the song

class Song:
    def __init__(self, name, step_seconds, bar_steps, scale, seed=1):
        self.name = name
        self.step = step_seconds
        self.bar_steps = bar_steps
        self.scale = set(scale)
        self.rng = np.random.default_rng(seed)
        self.sections = []
        self.buses = {}
        self.n = 0
        self.reverb = 0.14
        self.echo = (3, 0.32)  # steps, gain

    def section(self, chords, **parts):
        self.sections.append((chords.split(), parts))

    def at(self, step):
        return int(round(step * self.step * RATE))

    def add(self, bus, step, mono, pan=0.0, gain=1.0):
        if bus not in self.buses:
            self.buses[bus] = np.zeros((2, self.n))
        b = self.buses[bus]
        i = self.at(step) % self.n
        left, right = np.cos((pan + 1) * np.pi / 4) * gain, np.sin((pan + 1) * np.pi / 4) * gain
        x = mono
        while len(x):
            take = min(len(x), self.n - i)
            b[0, i:i + take] += x[:take] * left
            b[1, i:i + take] += x[:take] * right
            x = x[take:]
            i = 0

    # ---- instruments

    def tone(self, bus, step, steps, midi, duty=0.25, gain=0.3, pan=0.0, decay=0.35, sustain=0.65, vibrato=0.0,
             slide=0.0, detune=0.0, legato=False, release=0.05):
        seconds = steps * self.step
        held = seconds - (0.0 if legato else FRAME)
        n = int((held + release) * RATE)
        t = np.arange(n) / RATE
        semis = np.zeros(n)
        if vibrato:
            semis += vibrato * np.sin(2 * np.pi * 5.6 * np.maximum(0, t - 0.22)) * np.clip((t - 0.22) / 0.2, 0, 1)
        if slide:
            semis += slide * np.exp(-t / 0.035)
        f = hz(midi + semis + detune)
        y = triangle(f) if duty == "tri" else pulse(f, duty)
        self.add(bus, step, y * envelope(held + release, decay, sustain, release, held=held), pan, gain)

    def kick(self, step, gain=0.55):
        s = 0.16
        t = np.arange(int(s * RATE)) / RATE
        f = 45 + 170 * np.exp(-t / 0.025)
        y = triangle(f) * stepped(np.exp(-t / 0.07))
        y[: int(0.006 * RATE)] += noise(0.006, 9000) * 0.5
        self.add("drums", step, y, 0.0, gain)

    def snare(self, step, gain=0.3):
        s = 0.2
        t = np.arange(int(s * RATE)) / RATE
        y = noise(s, 11000) * stepped(np.exp(-t / 0.07))
        body = triangle(np.full(len(t), 196.0) * (1 + 0.6 * np.exp(-t / 0.02))) * stepped(np.exp(-t / 0.035))
        self.add("drums", step, y + 0.7 * body, 0.05, gain)

    def hat(self, step, gain=0.11, open_=False):
        s = 0.16 if open_ else 0.045
        t = np.arange(int(s * RATE)) / RATE
        y = noise(s, 28000) * stepped(np.exp(-t / (0.06 if open_ else 0.014)))
        self.add("drums", step, y, 0.25, gain)

    def crash(self, step, gain=0.16):
        s = 1.0
        t = np.arange(int(s * RATE)) / RATE
        self.add("drums", step, noise(s, 20000) * stepped(np.exp(-t / 0.3)), -0.2, gain)

    def clank(self, step, gain=0.14):
        s = 0.22
        t = np.arange(int(s * RATE)) / RATE
        self.add("drums", step, noise(s, 4200, short=True) * stepped(np.exp(-t / 0.06)), 0.35, gain)

    def tom(self, step, high=False, gain=0.42):
        s = 0.2
        t = np.arange(int(s * RATE)) / RATE
        f = (150 if high else 98) * (1 + 0.9 * np.exp(-t / 0.04))
        self.add("drums", step, triangle(f) * stepped(np.exp(-t / 0.09)), 0.15 if high else -0.15, gain)

    def tick(self, step, gain=0.06):
        s = 0.03
        t = np.arange(int(s * RATE)) / RATE
        self.add("drums", step, noise(s, 16000, short=True) * stepped(np.exp(-t / 0.008)), -0.3, gain)

    def drip(self, step, midi, gain=0.12):
        s = 0.18
        t = np.arange(int(s * RATE)) / RATE
        f = hz(midi) * (1 + 0.5 * np.exp(-t / 0.03))
        self.add("fx", step, pulse(f, 0.5) * stepped(np.exp(-t / 0.05)), float(self.rng.uniform(-0.7, 0.7)), gain)

    # ---- parts

    def harmonise(self, midi):
        """A diatonic third below, or a sixth when the third leaves the key."""
        for d in (3, 4):
            if (midi - d) % 12 in self.scale:
                return midi - d
        return midi - 3

    def play_melody(self, start, text, bus="lead", octave=0, harmony=None, **kw):
        notes, _ = parse_seq(text, self.bar_steps, f"{self.name} {bus}")
        for s, l, m in notes:
            m += 12 * octave
            self.tone(bus, start + s, l, m, **kw)
            if harmony is not None:
                hk = dict(kw)
                hk.update(harmony)
                self.tone("harmony", start + s, l, self.harmonise(m), **hk)

    def play_bass(self, start, chords, pattern, low=36, **kw):
        """A pattern of characters a step: 1 3 5 7 8 the chord's root, third, fifth, seventh, octave; 2 4 6 the
        second, fourth, sixth over the root; - holds; . rests."""
        bars = pattern if isinstance(pattern, list) else [pattern]
        for b, name in enumerate(chords):
            pc, q = chord(name)
            root = near(pc, low)
            pat = bars[b % len(bars)].replace(" ", "")
            assert len(pat) == self.bar_steps, (self.name, pat)
            i = 0
            while i < len(pat):
                c = pat[i]
                j = i + 1
                while j < len(pat) and pat[j] == "-":
                    j += 1
                if c not in ".-":
                    third = q[1] if len(q) > 2 else 4
                    seventh = q[3] if len(q) > 3 else 10
                    off = {"1": 0, "3": third, "5": 7,
                           "7": seventh, "8": 12, "2": 2, "4": 5, "6": 9 if third == 4 else 8}[c]
                    if c == "5":
                        off = 6 if q == QUALITY["dim"] or q == QUALITY["m7b5"] else 8 if q == QUALITY["aug"] else 7
                    bk = dict(kw)
                    bk["gain"] = bk.get("gain", 0.4) * 0.85  # Under the tune: the triangle carries a long way.
                    self.tone("bass", start + b * self.bar_steps + i, j - i, root + off, duty="tri", **bk)
                i = j

    def play_arp(self, start, chords, style, low=60, bus="arp", **kw):
        """Chord parts: 'frame' cycles the chord's notes every 1/60 s (the consoles' shimmer), 'up16'/'wave16' break it
        in sixteenths, 'pick' is a picked pattern for 6/8, 'pad' holds root and fifth on two notes."""
        for b, name in enumerate(chords):
            pc, q = chord(name)
            tones = [near(pc, low) + iv for iv in q[:3]]
            s0 = start + b * self.bar_steps
            if style == "frame":
                for beat in range(0, self.bar_steps, 2):
                    self.frame_arp(bus, s0 + beat, 2, tones, **kw)
            elif style in ("up16", "wave16", "bach"):
                order = {"up16": [0, 1, 2, 3], "wave16": [0, 1, 2, 3, 2, 1], "bach": [0, 2, 3, 1, 3, 2, 3, 1]}[style]
                full = tones + [tones[0] + 12]
                for i in range(self.bar_steps):
                    self.tone(bus, s0 + i, 1, full[order[i % len(order)]], **kw)
            elif style == "pick":
                full = tones + [tones[0] + 12, tones[1] + 12]
                for i, k in enumerate([0, 2, 3, 4, 3, 2]):
                    self.tone(bus, s0 + 2 * i, 2, full[k], **kw)
            elif style == "pad":
                self.tone(bus, s0, self.bar_steps, tones[0], legato=True, **kw)
                self.tone(bus, s0, self.bar_steps, tones[2], legato=True, **kw)

    def frame_arp(self, bus, step, steps, tones, duty=0.125, gain=0.1, pan=0.3, decay=0.12, sustain=0.5, **_):
        seconds = steps * self.step
        n = int(seconds * RATE)
        frame = np.arange(n) // int(FRAME * RATE)
        f = np.array([hz(m) for m in tones])[frame % len(tones)]
        y = pulse(f, duty) * envelope(seconds, decay, sustain, 0.02)
        self.add(bus, step, y, pan, gain)

    def play_drums(self, start, bars, patterns, fill=None):
        """Patterns of a character a step: k kick, s snare, h hat, o open hat, c crash, x clank, t T toms, i tick."""
        pats = patterns if isinstance(patterns, list) else [patterns]
        for b in range(bars):
            pat = (fill if fill and b == bars - 1 else pats[b % len(pats)]).replace(" ", "")
            assert len(pat) == self.bar_steps, (self.name, pat)
            for i, c in enumerate(pat):
                s = start + b * self.bar_steps + i
                {"k": self.kick, "s": self.snare, "h": self.hat, "c": self.crash, "x": self.clank, "i": self.tick,
                 "o": lambda s: self.hat(s, open_=True), "t": self.tom, "T": lambda s: self.tom(s, True),
                 ".": lambda s: None}[c](s)

    # ---- render

    def render(self):
        total = sum(len(c) for c, _ in self.sections) * self.bar_steps
        self.n = self.at(total)
        self.buses = {}
        pos = 0
        for chords, p in self.sections:
            bars = len(chords)
            for key in sorted(p):
                v = p[key]
                if key.startswith("lead") or key.startswith("counter"):
                    text, kw = v
                    self.play_melody(pos, text, bus="lead" if key.startswith("lead") else "counter", **kw)
                elif key.startswith("bass"):
                    pattern, kw = v
                    self.play_bass(pos, chords, pattern, **kw)
                elif key.startswith("arp"):
                    style, kw = v
                    self.play_arp(pos, chords, style, **kw)
                elif key.startswith("drums"):
                    pats, fill = v if isinstance(v, tuple) else (v, None)
                    self.play_drums(pos, bars, pats, fill)
                elif key.startswith("fx"):
                    v(self, pos, bars)
            pos += bars * self.bar_steps
        return self.mix()

    def mix(self):
        n = self.n
        out = np.zeros((2, n))
        for name, b in self.buses.items():
            out += b
            if name == "lead" and self.echo:
                d = self.at(self.echo[0])
                # The echo answers from the other side.
                out[0] += np.roll(b[1], d) * self.echo[1]
                out[1] += np.roll(b[0], d) * self.echo[1] * 0.7
        # A little room, convolved round the loop so its tail carries over the loop point.
        if self.reverb:
            ir_n = int(1.6 * RATE)
            t = np.arange(ir_n) / RATE
            spec_len = n
            for ch in range(2):
                ir = self.rng.standard_normal(ir_n) * np.exp(-t / 0.42)
                ir[: int(0.012 * RATE)] = 0
                irp = np.zeros(spec_len)
                irp[:ir_n] = ir
                X = np.fft.rfft(out[ch])
                H = np.fft.rfft(irp)
                freqs = np.fft.rfftfreq(spec_len, 1 / RATE)
                H *= 1 / (1 + (freqs / 3500) ** 2)
                wet = np.fft.irfft(X * H, spec_len)
                wet *= self.reverb / (np.sqrt(np.mean(ir ** 2) * ir_n) + 1e-9)
                out[ch] += wet
        # Soften the top (the old chips through a TV speaker) and take out rumble, round the loop.
        freqs = np.fft.rfftfreq(n, 1 / RATE)
        shape = 1 / np.sqrt(1 + (freqs / 11000) ** 4) * (freqs / np.sqrt(freqs ** 2 + 30 ** 2))
        for ch in range(2):
            out[ch] = np.fft.irfft(np.fft.rfft(out[ch]) * shape, n)
        # One loudness for every track, peaks rounded off.
        rms = np.sqrt(np.mean(out ** 2))
        out *= 10 ** (-16 / 20) / rms
        over = np.abs(out) > 0.7
        out[over] = np.sign(out[over]) * (0.7 + 0.29 * np.tanh((np.abs(out[over]) - 0.7) / 0.29))
        return out


def write(name, data, preview=None):
    path = os.path.join(OUT, name + ".wav")
    pcm = (np.clip(data.T, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    peak = np.max(np.abs(data))
    print(f"{name}: {data.shape[1] / RATE:.2f} s, peak {peak:.2f} -> {path}")
    if preview:
        os.makedirs(preview, exist_ok=True)
        subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "192000", path,
                        os.path.join(preview, name + ".m4a")], check=True)


# ================================================================== the tracks

D_MINOR = [2, 4, 5, 7, 9, 10, 0, 1]


def menu():
    """The Wild Arrow Company: a heroic, wistful theme in D minor."""
    s = Song("menu", 60 / 96 / 4, 16, D_MINOR, seed=11)
    lead = dict(duty=0.25, gain=0.3, vibrato=0.22, decay=0.4, sustain=0.7, pan=-0.1)
    bass = ("1-----1-5---8---", dict(gain=0.42, sustain=0.8, decay=0.5))
    A = "Dm Bb F C Dm Bb Gm A"
    theme = ("d5:6 e5:2 f5:4 a5:4 | g5:6 f5:2 d5:8 | c5:4 f5:4 a5:4 c6:4 | g5:12 e5:4 | "
             "d5:6 e5:2 f5:4 a5:4 | bb5:6 a5:2 g5:4 f5:4 | g5:4 bb5:4 d6:4 c6:2 bb5:2 | a5:12 r:4")
    beat = ["k.......s.......", "k.....k.s......."]
    # Intro: the chords shimmering, the bass, a slow call on the lead.
    s.section(A, arp=("frame", dict(gain=0.09, low=62)), bass=bass,
              lead=("a4:16 | bb4:16 | c5:16 | e5:16 | f5:16 | d5:16 | g5:8 bb5:8 | a5:12 r:4",
                    dict(duty=0.5, gain=0.16, vibrato=0.15, decay=1.2, sustain=0.6, pan=-0.2)),
              drums=(["i...i...i...i..."], "i...i...i.T.T.Tt"))
    s.section(A, arp=("frame", dict(gain=0.08, low=62)), bass=bass, lead=(theme, lead),
              drums=(beat, "k.......s...s.ss"))
    s.section(A, arp=("up16", dict(duty=0.125, gain=0.06, low=57, decay=0.06, sustain=0.2, pan=0.35)),
              bass=("1-1-5-1-8-1-5-1-", dict(gain=0.42)), lead=(theme, dict(lead, harmony=dict(duty=0.5, gain=0.13, pan=0.3, vibrato=0.0))),
              drums=(["k.h.s.h.k.h.s.h.", "k.h.s.h.k.k.s.h."], "k.h.s.h.s.s.ssss"))
    bridge = ("a5:4 c6:4 f6:6 e6:2 | e6:4 d6:4 c6:8 | d6:4 c6:4 a5:6 f5:2 | g5:12 r:4 | "
              "a5:4 c6:4 f6:6 g6:2 | e6:8 c6:8 | d6:4 f6:4 bb5:4 d6:4 | c#6:16")
    s.section("F C Dm Bb F C Bb A", arp=("pad", dict(duty=0.5, gain=0.06, low=55, decay=1.5, sustain=0.5, pan=0.3)),
              bass=("1-------5-------", dict(gain=0.4, sustain=0.8, decay=0.8)),
              lead=(bridge, dict(lead, duty=0.125, gain=0.26)),
              drums=(["k...h...s...h..."], "k...h...s.s.T.tt"))
    return s


def camp():
    """Embers at the Camp: a fireside tune in 6/8, picked chords and a soft flute-like lead."""
    s = Song("town", 60 / 168 / 2, 12, [7, 9, 11, 0, 2, 4, 6], seed=12)
    s.reverb = 0.2
    lead = dict(duty=0.5, gain=0.22, vibrato=0.2, decay=0.6, sustain=0.55, pan=-0.1)
    pick = ("pick", dict(duty=0.125, gain=0.11, low=55, decay=0.25, sustain=0.25, pan=0.3))
    bass = ("1-----5-----", dict(gain=0.42, decay=0.6, sustain=0.6))
    A = "G Em C D G Em Am D"
    a_tune = ("b4:4 d5:2 g5:4 f#5:2 | e5:6 d5:2 b4:4 | c5:4 e5:2 g5:4 e5:2 | d5:10 r:2 | "
              "b4:4 d5:2 g5:4 a5:2 | b5:6 a5:2 g5:4 | e5:4 g5:2 c6:4 b5:2 | a5:10 r:2")
    b_tune = ("e6:6 d6:4 c6:2 | b5:6 g5:6 | c6:4 b5:2 a5:4 g5:2 | e5:6 g5:6 | "
              "c6:4 d6:2 e6:4 g6:2 | d6:6 b5:6 | a5:4 b5:2 c6:4 a5:2 | f#5:6 a5:4 r:2")
    shaker = ["i.i.i.i.i.i.", "k.i.i.i.i.i."]
    s.section(A, arp=pick, bass=bass, drums=(["k.....i....."], "k.....i.i.i."))
    s.section(A, arp=pick, bass=bass, lead=(a_tune, lead), drums=shaker)
    s.section("C G Am Em C G D D", arp=pick, bass=("1-----5---3-", dict(gain=0.42, decay=0.6, sustain=0.6)),
              lead=(b_tune, lead), drums=(["k.i.i.T.i.i.", "k.i.i.i.i.i."], "k.i.T.T.t.t."))
    s.section(A, arp=pick, bass=bass,
              lead=(a_tune, dict(lead, octave=1, gain=0.16, harmony=dict(duty=0.25, gain=0.12, pan=0.3, vibrato=0.0))),
              drums=shaker)
    return s


def thornwood():
    """Into the Thornwood: a running adventure in A minor."""
    s = Song("thornwood", 60 / 140 / 4, 16, [9, 11, 0, 2, 4, 5, 7, 8], seed=13)
    lead = dict(duty=0.25, gain=0.28, vibrato=0.2, decay=0.3, sustain=0.65, pan=-0.1)
    bass = ("1-8-1-8-1-8-1-8-", dict(gain=0.4, decay=0.15, sustain=0.6))
    arp = ("frame", dict(gain=0.075, low=64))
    beat = ["k.h.s.h.k.k.s.h.", "k.h.s.h.k.h.s.hk"]
    A = "Am F G Em Am F G E"
    a_tune = ("a4:3 c5:3 e5:2 a5:4 g5:2 e5:2 | f5:6 e5:2 c5:4 a4:4 | b4:3 d5:3 g5:2 b5:4 a5:2 g5:2 | e5:8 d5:4 b4:4 | "
              "a4:3 c5:3 e5:2 a5:4 b5:2 c6:2 | d6:4 c6:2 a5:2 f5:4 a5:4 | g5:4 b5:4 d6:4 b5:4 | g#5:12 r:4")
    b_tune = ("e6:6 d6:2 c6:4 g5:4 | d6:6 c6:2 b5:4 g5:4 | c6:4 b5:4 a5:4 e5:4 | f5:6 g5:2 a5:8 | "
              "e6:6 d6:2 c6:4 e6:4 | g6:6 f6:2 d6:4 b5:4 | c6:4 a5:4 f5:4 a5:4 | b5:8 g#5:8")
    s.section(A, arp=arp, bass=bass, drums=(["k...k...k...k.h.", "k.h.k.h.k.h.k.hh"], "k.h.s.h.s.s.ssss"))
    s.section(A, arp=arp, bass=bass, lead=(a_tune, lead), drums=(beat, "k.h.s.h.k.s.s.ss"))
    s.section("C G Am F C G F E", arp=("wave16", dict(duty=0.125, gain=0.055, low=60, decay=0.05, sustain=0.2, pan=0.35)),
              bass=("1-1-5-1-8-1-5-1-", dict(gain=0.4, decay=0.15, sustain=0.6)), lead=(b_tune, lead),
              drums=(["c.h.s.h.k.k.s.h.", "k.h.s.h.k.h.s.h.", "k.h.s.h.k.k.s.h.", "k.h.s.h.k.h.s.hk"], "k.s.s.s.T.T.t.t."))
    s.section(A, arp=arp, bass=bass,
              lead=(a_tune, dict(lead, harmony=dict(duty=0.5, gain=0.12, pan=0.3, vibrato=0.0))),
              drums=(beat, "k.h.s.h.k.k.ssss"))
    # The breath: the wood goes quiet, a call and answer over held chords.
    s.section("Am Am F F Dm Dm E E", arp=("pad", dict(duty=0.5, gain=0.05, low=57, decay=2.0, sustain=0.45, pan=0.3)),
              bass=("1---------------", dict(gain=0.36, decay=1.0, sustain=0.5)),
              counter=("e5:8 a5:8 | c6:12 b5:4 | a5:8 c6:8 | f5:16 | d5:8 f5:8 | a5:12 g5:4 | g#5:8 b5:8 | e5:12 r:4",
                       dict(duty=0.125, gain=0.2, vibrato=0.25, decay=0.8, sustain=0.5, pan=-0.15)),
              drums=(["k.......h.......", "k...........h..."], "k.h.k.h.s.s.ssss"))
    return s


def gaol():
    """Iron and Chain: a grim march in E minor, iron clanking on the offbeats."""
    s = Song("gaol", 60 / 108 / 4, 16, [4, 6, 7, 9, 11, 0, 3, 5], seed=14)
    lead = dict(duty=0.125, gain=0.27, vibrato=0.18, decay=0.4, sustain=0.65, pan=-0.1)
    ost = ("1-1-2-1-1-1-4-2-", dict(gain=0.44, decay=0.12, sustain=0.55))
    A = "Em Em F Em Am Em B B"
    a_tune = ("e5:8 g5:4 f#5:4 | e5:4 d#5:4 e5:8 | f5:8 a5:4 g5:4 | e5:12 r:4 | "
              "a5:6 c6:2 b5:4 a5:4 | g5:6 f#5:2 e5:8 | d#5:4 f#5:4 a5:4 g5:4 | f#5:12 r:4")
    b_tune = ("a5:4 a5:2 b5:2 c6:8 | e6:4 d6:4 c6:4 b5:4 | b5:4 a5:4 g5:2 f#5:2 d#5:4 | e5:16 | "
              "c6:4 c6:2 d6:2 e6:8 | g6:4 f6:4 e6:4 c6:4 | f6:4 e6:4 d6:2 c6:2 a5:4 | b5:8 d#6:8")
    s.section(A, bass=ost, drums=(["k...x...k...x...", "k...x...k.k.x..x"], "k...x...s.s.ssss"),
              arp=("pad", dict(duty=0.5, gain=0.045, low=52, decay=2.0, sustain=0.45, pan=0.3)))
    s.section(A, bass=ost, lead=(a_tune, lead), arp=("pad", dict(duty=0.5, gain=0.045, low=52, decay=2.0, sustain=0.45, pan=0.3)),
              drums=(["k...x.h.s...x.h.", "k...x.h.s.k.x.h."], "k...x.h.s.s.s.ss"))
    s.section("Am C B Em Am C F B", bass=("1.1.1.1.1.1.5.5.", dict(gain=0.44, decay=0.1, sustain=0.5)),
              arp=("frame", dict(gain=0.07, low=59, duty=0.25)), lead=(b_tune, dict(lead, duty=0.25)),
              drums=(["c.x.s.x.k.kxs.x.", "k.x.s.x.k.kxs.x.", "k.x.s.x.k.kxs.x.", "k.x.s.x.k.kxs.xx"], "kTkTsTsTt.t.ssss"))
    s.section(A, bass=ost, lead=(a_tune, dict(lead, octave=-1, gain=0.3, duty=0.25, harmony=dict(duty=0.125, gain=0.12, pan=0.3))),
              arp=("frame", dict(gain=0.055, low=64, duty=0.125)),
              drums=(["k...x.h.s...x.h.", "k...x.h.s.k.x.h."], "k...x.h.s.s.ssss"))
    return s


def library():
    """Ash and Vellum: harpsichord-like broken chords in C minor, a mournful lead, embers crackling."""
    s = Song("library", 60 / 92 / 4, 16, [0, 2, 3, 5, 7, 8, 11, 10], seed=15)
    s.reverb = 0.22
    lead = dict(duty=0.5, gain=0.22, vibrato=0.28, decay=0.8, sustain=0.6, pan=-0.1)
    harp = ("bach", dict(duty=0.125, gain=0.13, low=55, decay=0.1, sustain=0.15, pan=0.3))
    lone = ("bach", dict(duty=0.25, gain=0.2, low=55, decay=0.12, sustain=0.2, pan=0.2))
    held = ("1---------------", dict(gain=0.34, decay=1.5, sustain=0.6))
    walk = ("1---5---8---5---", dict(gain=0.4, decay=0.5, sustain=0.5))

    def embers(song, pos, bars):
        for i in range(bars * song.bar_steps):
            if song.rng.random() < 0.18:
                song.tick(pos + i + song.rng.random() * 0.5, gain=float(song.rng.uniform(0.02, 0.06)))

    A = "Cm Ab Fm G Cm Ab Ddim G"
    a_tune = ("g5:6 ab5:2 g5:4 eb5:4 | c6:8 bb5:4 ab5:4 | ab5:6 g5:2 f5:4 c5:4 | b4:8 d5:4 g5:4 | "
              "g5:6 ab5:2 g5:4 c6:4 | eb6:8 d6:4 c6:4 | ab5:4 f5:4 d5:4 f5:4 | g5:8 f5:4 d5:4")
    b_tune = ("c5:4 eb5:4 ab5:8 | g5:6 f5:2 eb5:8 | ab5:4 g5:4 f5:4 eb5:4 | g5:12 r:4 | "
              "c6:4 bb5:4 ab5:4 c6:4 | bb5:6 ab5:2 g5:8 | f5:4 ab5:4 c6:4 b5:4 | d6:8 b5:8")
    s.section("Cm Ab Fm G", arp=lone, bass=held, fx=embers)
    s.section(A, arp=harp, bass=walk, lead=(a_tune, lead), fx=embers,
              drums=(["k.......i.......", "k.......i...i..."]))
    s.section("Ab Eb Fm Cm Ab Eb Fm G", arp=harp, bass=("1---3---5---3---", dict(gain=0.4, decay=0.5, sustain=0.5)),
              lead=(b_tune, dict(lead, duty=0.25, gain=0.24)), fx=embers,
              drums=(["k...i...s...i...", "k...i...s...i.i."], "k...i...s.s.T.t."))
    s.section(A, arp=harp, bass=walk,
              lead=(a_tune, dict(lead, harmony=dict(duty=0.25, gain=0.11, pan=0.3, vibrato=0.0))), fx=embers,
              drums=(["k...i...s...i...", "k...i...s...i.i."]))
    s.section("Cm Ab Fm G", arp=lone, bass=held, fx=embers,
              counter=("c5:16 | c5:16 | c5:8 ab4:8 | b4:16", dict(duty=0.5, gain=0.14, vibrato=0.2, decay=1.5, sustain=0.5)))
    return s


def rift():
    """The Hollow Below: B minor with a tritone's unease, detuned pulses, deep echoes, water dripping."""
    s = Song("rift", 60 / 116 / 4, 16, [11, 1, 2, 4, 6, 7, 9, 10], seed=16)
    s.reverb = 0.34
    s.echo = (6, 0.38)
    lead = dict(duty=0.25, gain=0.22, vibrato=0.3, decay=0.6, sustain=0.6, pan=-0.15)
    sub = ("1---------------", dict(gain=0.42, decay=2.0, sustain=0.7))

    def drips(song, pos, bars):
        for b in range(bars):
            for _ in range(2):
                i = int(song.rng.integers(0, song.bar_steps))
                song.drip(pos + b * song.bar_steps + i, int(song.rng.choice([83, 86, 88, 90, 95])))

    A = "Bm G Bm F Bm Em C F#"
    a_tune = ("f#5:4 b5:4 c#6:2 d6:6 | b5:8 g5:4 a5:4 | f#5:4 d5:4 b4:8 | c6:6 a5:2 f5:8 | "
              "f#5:4 b5:4 d6:4 f#6:4 | e6:8 g6:4 e6:4 | c6:8 e6:4 g6:4 | f#6:8 a#5:8")
    b_tune = ("g5:4 f#5:4 e5:4 b5:4 | d6:6 c#6:2 b5:8 | e6:4 c6:4 g5:4 c6:4 | c#6:6 a#5:2 f#5:8 | "
              "g6:4 f#6:4 e6:4 b5:4 | d6:6 e6:2 f#6:8 | g6:4 d6:4 b5:4 g5:4 | f#5:8 a#5:4 c#6:4")
    shimmer = ("up16", dict(duty=0.125, gain=0.05, low=59, decay=0.05, sustain=0.2, pan=0.4))
    s.section(A, arp=shimmer, bass=sub, fx=drips)
    s.section(A, arp=shimmer, bass=("1-----1-----5-1-", dict(gain=0.42, decay=0.3, sustain=0.6)), fx=drips,
              lead=(a_tune, lead), counter=(a_tune, dict(lead, detune=0.12, gain=0.1, pan=0.4, vibrato=0.0)),
              drums=(["k.......s.......", "k.....k.s......."], "k.......s...T.t."))
    s.section("Em Bm C F# Em Bm G F#", arp=("frame", dict(gain=0.06, low=59)), fx=drips,
              bass=("1-1-1-1-1-1-1-8-", dict(gain=0.42, decay=0.12, sustain=0.6)),
              lead=(b_tune, dict(lead, duty=0.5, gain=0.2)), counter=(b_tune, dict(lead, duty=0.5, detune=-0.12, gain=0.09, pan=0.4, vibrato=0.0)),
              drums=(["k.h.s.h.k.h.s.h.", "k.h.s.h.k.k.s.h."], "k.h.s.h.T.T.t.t."))
    s.section(A, arp=shimmer, bass=("1-----1-----5-1-", dict(gain=0.42, decay=0.3, sustain=0.6)), fx=drips,
              lead=(a_tune, dict(lead, octave=-1, gain=0.26, harmony=dict(duty=0.125, gain=0.1, pan=0.4, vibrato=0.0))),
              drums=(["k.......s...h...", "k.....k.s...h..."], "k.......s.s.ssss"))
    return s


def boss():
    """Teeth of the Hunt: D minor, driving, for every boss."""
    s = Song("boss", 60 / 164 / 4, 16, D_MINOR, seed=17)
    s.echo = (2, 0.25)
    lead = dict(duty=0.25, gain=0.28, vibrato=0.18, decay=0.25, sustain=0.7, pan=-0.1)
    drive = ("1111818111118181", dict(gain=0.42, decay=0.08, sustain=0.6))
    arp = ("frame", dict(gain=0.08, low=62, duty=0.125))
    beat = ["k.h.s.hkk.h.s.h.", "k.hks.hkk.hks.hs"]
    A = "Dm Dm Bb C Dm Dm Bb A"
    a_tune = ("d5:2 d5:2 a5:4 f5:2 e5:2 d5:4 | c5:2 d5:2 f5:4 e5:4 a4:4 | d5:2 d5:2 bb5:4 a5:2 g5:2 f5:4 | "
              "e5:2 f5:2 g5:4 c6:4 e5:4 | d6:2 d6:2 a5:4 c6:2 bb5:2 a5:4 | f5:4 a5:4 d6:8 | "
              "bb5:4 a5:4 g5:4 f5:4 | e5:4 c#5:4 a5:8")
    b_tune = ("g5:6 a5:2 bb5:8 | a5:4 c#6:4 e6:8 | f6:6 e6:2 d6:8 | f6:4 d6:4 bb5:8 | "
              "g6:6 f6:2 d6:8 | e6:4 c#6:4 a5:8 | d6:4 f6:4 bb6:4 a6:4 | a6:8 g6:2 f6:2 e6:2 c#6:2")
    s.section("Dm Dm Bb A", bass=drive, arp=arp, drums=(["k.k.s.k.k.k.s.k.", "k.k.s.k.k.k.s.kk"], "kTkTsTsTs.s.ssss"))
    s.section(A, bass=drive, arp=arp, lead=(a_tune, lead), drums=(beat, "k.hks.hkk.s.ssss"))
    s.section("Gm A Dm Bb Gm A Bb A", bass=("1-1-8-1-1-1-8-5-", dict(gain=0.42, decay=0.08, sustain=0.6)),
              arp=("wave16", dict(duty=0.125, gain=0.055, low=57, decay=0.04, sustain=0.2, pan=0.35)),
              lead=(b_tune, dict(lead, duty=0.5, gain=0.25)),
              drums=(["c.hks.hkk.hks.h.", "k.hks.hkk.hks.hs", "k.hks.hkk.hks.h.", "k.hks.hkk.hks.hs"], "kTkTsTsTttttssss"))
    s.section(A, bass=drive, arp=arp, lead=(a_tune, dict(lead, octave=1, gain=0.22, harmony=dict(duty=0.5, gain=0.13, pan=0.3, vibrato=0.0))),
              drums=(beat, "k.hks.hks.s.ssss"))
    s.section("Dm Bb Gm A", bass=("1---1---1-1-1---", dict(gain=0.44, decay=0.2, sustain=0.6)),
              drums=(["k..Tk..tk..Tk.tt"], "kTkTtTtTs.s.ssss"),
              counter=("d4:16 | d4:16 | d4:16 | c#4:16", dict(duty=0.5, gain=0.14, decay=1.0, sustain=0.6)))
    return s


TRACKS = {"menu": menu, "town": camp, "thornwood": thornwood, "gaol": gaol, "library": library, "rift": rift, "boss": boss}

if __name__ == "__main__":
    wanted = [a for a in sys.argv[1:] if not a.startswith("-")] or list(TRACKS)
    preview = os.environ.get("PREVIEW")
    for name in wanted:
        write(name, TRACKS[name]().render(), preview)
