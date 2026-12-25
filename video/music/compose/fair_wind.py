"""🎵 "Fair Wind": MarketNavi's own music for fair weather (25 Dec 2026).

YouTube blocked a Short because the composer of a free Pixabay track had registered it with Content ID, and free tracks can
be registered at any time. This one is ours: written here, note by note, and played by FluidR3 (Frank Wen's sampled
instruments, MIT licence), so nobody can claim it. D major, 102 beats a minute, 48 bars, loops without a gap.

    apt-get install fluidsynth fluid-soundfont-gm; pip install mido pedalboard
    python video/music/compose/fair_wind.py <out.wav>
"""
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import mido
import numpy as np
from pedalboard import Compressor, HighpassFilter, HighShelfFilter, Limiter, LowShelfFilter, Pedalboard, Reverb

FONT, RATE, BPM = "/usr/share/sounds/sf2/FluidR3_GM.sf2", 44100, 102
BEAT = 60 / BPM
rng = random.Random(25)

# Each bar: (bass note, chord notes) per half bar
D, A_C, Bm, G, D_F, Em, A, Fm, As = ((38, (62, 66, 69, 74)), (37, (61, 64, 69, 73)), (35, (62, 66, 69, 71)), (43, (62, 67, 71, 74)),
                                     (42, (62, 66, 69, 74)), (40, (64, 67, 71, 74)), (45, (61, 64, 69, 73)), (42, (61, 66, 69, 73)),
                                     (45, (62, 64, 69, 74)))
VERSE = [(D, D), (A_C, A_C), (Bm, Bm), (G, G), (D_F, D_F), (G, G), (Em, A), (D, D)]
LIFT = [(G, G), (A, A), (Fm, Fm), (Bm, Bm), (G, G), (A, A), (D, D), (As, A)]
INTRO = [(D, D), (G, G), (D, D), (As, A)]
R = None
TUNE_V = [[(R, 1), (78, 1), (81, 1.5), (78, .5)], [(76, 2.5), (73, .5), (76, 1)], [(74, 1), (78, 1), (81, 1.5), (83, .5)],
          [(81, 1), (79, .5), (78, .5), (74, 2)], [(R, .5), (74, .5), (78, 1), (81, 1), (83, 1)], [(83, 1.5), (81, .5), (79, 1), (78, 1)],
          [(76, 1), (79, 1), (78, .5), (76, .5), (73, 1)], [(74, 3.5), (R, .5)]]
TUNE_L = [[(83, 1), (86, 1.5), (83, .5), (81, 1)], [(81, .5), (83, .5), (85, 1), (81, 2)], [(78, .5), (81, .5), (85, 1.5), (83, .5), (81, 1)],
          [(83, 2), (78, 1), (81, 1)], [(79, 1), (83, 1.5), (81, .5), (79, 1)], [(78, .5), (76, .5), (81, 2), (79, 1)],
          [(78, 1.5), (76, .5), (74, 2)], [(76, 2.5), (R, 1.5)]]
FORM = [("intro", INTRO, None), ("v1", VERSE, TUNE_V), ("v2", VERSE, TUNE_V), ("l1", LIFT, TUNE_L), ("v3", VERSE, TUNE_V),
        ("l2", LIFT, TUNE_L), ("tag", INTRO, None)]
BARS = sum(len(c) for _, c, _ in FORM)
SCALE = {2, 4, 6, 7, 9, 11, 1}


def below(note, steps):
    """The note this many scale steps under: a second voice."""
    while steps:
        note -= 1
        steps -= note % 12 in SCALE
    return note


parts = {k: [] for k in ("guitar", "piano", "pad", "strings", "bass", "tune", "flute", "bells", "drums")}


def add(part, at, note, length, loud, loose=.012):
    at = max(0, at * BEAT + rng.gauss(0, loose))
    parts[part].append((at, note, length * BEAT, max(1, min(127, int(loud + rng.gauss(0, 4))))))


bar = 0
for name, chords, tune in FORM:
    n = len(chords)
    full, lifted = name in ("l1", "l2", "v3"), name.startswith("l")
    for b, halves in enumerate(chords):
        t0 = (bar + b) * 4
        for h, (low, chord) in enumerate(halves):
            t = t0 + 2 * h
            pick = [chord[0], chord[2], chord[1], chord[3]] if h == 0 else [chord[2], chord[1], chord[3], chord[1]]
            for i, note in enumerate(pick):                                         # finger-picked guitar, eighth notes
                add("guitar", t + i / 2, note, 1.1, 74 - 9 * (i % 2) + 5 * lifted)
            if h == 0 or halves[0] is not halves[1]:
                long = 4 if halves[0] is halves[1] else 2
                for note in chord[:3]:
                    add("pad", t, note, long, 52)
                if full:
                    for note in (chord[0], chord[2], chord[3] + (12 if chord[3] < 73 else 0)):
                        add("strings", t, note, long, 58 + 8 * (name == "l2"))
            add("bass", t, low, 1.4 if name != "intro" else 1.9, 74)
            if h == 1 and name not in ("intro", "tag"):
                add("bass", t + 1.5, low + (7 if b % 2 else 12), .45, 58)
            if name != "intro":                                                     # soft piano chords off the beat
                for note in chord[1:]:
                    add("piano", t + .02, note, 1.8, 46)
                    add("piano", t + 1.5, note, .45, 38)
        if name in ("v2", "l1", "l2", "tag") and b % 2 == 0:
            for i, note in enumerate((halves[0][1][1], halves[0][1][2], halves[0][1][3])):
                add("bells", t0 + 2 + i / 2, note + 12, 1.2, 40 + 4 * i)
        if name != "intro":                                                         # shaker, a soft kick and a brush tap
            for i in range(8):
                add("drums", t0 + i / 2, 82, .2, (50 if i % 2 else 34) + 6 * lifted, .006)
            if name != "v1":
                add("drums", t0, 36, .3, 58, .005)
                add("drums", t0 + 2.5, 36, .3, 46, .005)
                add("drums", t0 + 1, 37, .2, 40, .005)
                add("drums", t0 + 3, 37, .2, 42, .005)
        if tune:
            t = t0
            for note, length in tune[b]:
                if note:
                    add("tune", t, note, length * .97, 78 + 6 * lifted + 4 * (t % 4 == 0))
                    if name in ("v2", "v3", "l2"):
                        add("flute", t, below(note, 2) if name == "l2" else note, length * .95, 60)
                t += length
    bar += n
assert bar == BARS == 48, bar

# instrument, volume, left to right, room
BAND = {"guitar": (25, .62, -.35, .16), "piano": (0, .34, .3, .22), "pad": (89, .30, 0, .3), "strings": (48, .40, .15, .3),
        "bass": (32, .72, 0, .04), "tune": (0, .60, .05, .24), "flute": (73, .30, -.15, .3), "bells": (9, .15, .45, .32), "drums": (0, .30, .1, .1)}
LONG = BARS * 4 * BEAT
WHOLE = int(round(LONG * RATE))


def play(part):
    program, loud, side, room = BAND[part]
    mid = mido.MidiFile(ticks_per_beat=960)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    chan = 9 if part == "drums" else 0
    track.append(mido.MetaMessage("set_tempo", tempo=500000))                        # 1920 ticks a second
    track.append(mido.Message("program_change", channel=chan, program=program))
    events = []
    for at, note, length, vel in parts[part]:
        events += [(at, 1, note, vel), (at + length, 0, note, 0)]
    now = 0
    for at, on, note, vel in sorted(events):
        tick = int(at * 1920)
        track.append(mido.Message("note_on" if on else "note_off", channel=chan, note=note, velocity=vel, time=max(0, tick - now)))
        now = max(now, tick)
    with tempfile.TemporaryDirectory() as d:
        mid.save(f"{d}/p.mid")
        subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.6", "-R", "0", "-C", "0", "-r", str(RATE), "-T", "raw", "-O", "float",
                        "-F", f"{d}/p.raw", FONT, f"{d}/p.mid"], check=True, capture_output=True)
        x = np.fromfile(f"{d}/p.raw", np.float32).reshape(-1, 2).T.copy()
    need = WHOLE + 6 * RATE
    x = np.pad(x, ((0, 0), (0, max(0, need - x.shape[1]))))[:, :need]
    x = x / (np.sqrt((x ** 2).mean()) + 1e-9) * .08
    x = Pedalboard([HighpassFilter(35 if part == "bass" else 110), Reverb(room_size=.55, wet_level=room, dry_level=1 - room / 2, width=1)])(x, RATE)
    return x * loud * np.array([[1 - max(0, side)], [1 + min(0, side)]])


mix = sum(play(p) for p in BAND).astype(np.float32)
loop = mix[:, :WHOLE].copy()
loop[:, : mix.shape[1] - WHOLE] += mix[:, WHOLE:]                                     # what still rings plays into the next round
two = np.concatenate([loop, loop], axis=1)
two = Pedalboard([LowShelfFilter(250, 1.5), HighShelfFilter(3000, -7), Compressor(-20, 2, 20, 250)])(two, RATE)
loop = two[:, WHOLE:]
loop = Pedalboard([Limiter(-1.5)])(loop / np.abs(loop).max() * .8, RATE)
out = Path(sys.argv[1] if len(sys.argv) > 1 else "fair_wind.wav")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-", str(out)],
               input=np.ascontiguousarray(loop.T.astype(np.float32)).tobytes(), check=True)
print(f"{out}: {LONG:.1f} s")
