"""🎵 "Shore Leave": MarketNavi's own quayside waltz for the weekly commodities and currencies video (27 Dec 2026).

Ours, like Fair Wind: written here, note by note, and played by FluidR3 (Frank Wen's sampled instruments, MIT licence), so
nobody can claim it. A minor, 3/4, 104 beats a minute, 48 bars, loops without a gap.

    apt-get install fluidsynth fluid-soundfont-gm; pip install mido pedalboard
    python video/music/compose/shore_leave.py <out.wav>
"""
import random
import subprocess
import sys
import tempfile

import mido
import numpy as np
from pedalboard import Compressor, HighpassFilter, HighShelfFilter, Limiter, LowShelfFilter, Pedalboard, Reverb

FONT, RATE, BPM = "/usr/share/sounds/sf2/FluidR3_GM.sf2", 44100, 104
BEAT = 60 / BPM
rng = random.Random(27)
R = None
Am, Dm, F, C, E, G, Em = ((45, (57, 60, 64)), (38, (57, 62, 65)), (41, (57, 60, 65)), (36, (55, 60, 64)), (40, (56, 59, 64)),
                          (43, (55, 59, 62)), (40, (55, 59, 64)))
VERSE = [Am, Am, Dm, Am, F, C, E, E, Am, G, C, F, Dm, Am, E, Am]
LIFT = [C, G, Am, Em, F, C, Dm, E, C, G, Am, Em, F, C, E, Am]
TUNE_V = [[(76, 1.5), (72, .5), (69, 1)], [(71, 1), (72, 1), (76, 1)], [(77, 1.5), (74, .5), (69, 1)], [(72, 2), (R, 1)],
          [(69, 1), (72, 1), (77, 1)], [(76, 1.5), (74, .5), (72, 1)], [(71, 1), (68, 1), (71, 1)], [(64, 2), (R, 1)],
          [(76, 1.5), (72, .5), (69, 1)], [(71, 1), (74, 1), (79, 1)], [(76, 2), (72, 1)], [(69, .5), (72, .5), (77, 1), (76, 1)],
          [(74, 1.5), (72, .5), (69, 1)], [(72, 1), (71, .5), (69, .5), (64, 1)], [(68, 1), (71, 1), (74, 1)], [(72, .5), (71, .5), (69, 2)]]
TUNE_L = [[(79, 2), (76, 1)], [(74, 1), (79, 1), (83, 1)], [(81, 1.5), (79, .5), (76, 1)], [(79, 2), (76, 1)],
          [(77, 1), (81, 1), (84, 1)], [(83, .5), (81, .5), (79, 1), (76, 1)], [(77, 1.5), (76, .5), (74, 1)], [(76, 1), (80, 1), (83, 1)],
          [(79, 2), (76, 1)], [(74, 1), (79, 1), (83, 1)], [(81, 1.5), (79, .5), (76, 1)], [(79, 2), (76, 1)],
          [(81, 1.5), (77, .5), (72, 1)], [(76, 1), (79, 1), (76, 1)], [(74, 1), (71, 1), (68, 1)], [(69, 2.5), (R, .5)]]
FORM = [("intro", [Am, Am, Dm, E], None), ("v1", VERSE, TUNE_V), ("lift", LIFT, TUNE_L), ("v2", VERSE[8:], TUNE_V[8:]), ("tag", [Am, Dm, E, Am], None)]
BARS = sum(len(c) for _, c, _ in FORM)
parts = {k: [] for k in ("guitar", "bass", "tune", "second", "strings", "mandolin", "drums")}


def add(part, at, note, length, loud, loose=.012):
    parts[part].append((max(0, at * BEAT + rng.gauss(0, loose)), note, length * BEAT, max(1, min(127, int(loud + rng.gauss(0, 4))))))


bar = 0
for name, chords, tune in FORM:
    for b, (low, chord) in enumerate(chords):
        t0 = (bar + b) * 3
        add("bass", t0, low if b % 2 == 0 or name == "intro" else low + 7, 1.6, 76)
        for beat in (1, 2):                                                       # oom-pah-pah, softly
            for i, note in enumerate(chord):
                add("guitar", t0 + beat + i * .02, note, .8, 62 - 6 * (beat == 2))
        if name in ("lift", "v2", "tag"):
            for note in chord:
                add("strings", t0, note, 3, 50)
        if name in ("lift", "intro", "tag") and b % 2 == (1 if name == "lift" else 0):
            for i in range(6):                                                    # a mandolin's answer
                add("mandolin", t0 + i / 2, chord[(0, 1, 2, 1, 2, 1)[i]] + 12, .5, 46 + 3 * i)
        if name not in ("intro",):
            add("drums", t0, 36, .3, 44, .005)
            add("drums", t0 + 1, 42, .2, 34, .006)
            add("drums", t0 + 2, 42, .2, 30, .006)
        if tune:
            t = t0
            for note, length in tune[b]:
                if note:
                    add("tune", t, note, length * .98, 80 + 5 * (t % 3 == 0))
                    if name != "v1":
                        add("second", t, note - 12, length * .95, 58)
                t += length
    bar += len(chords)
assert bar == BARS == 48, bar
BAND = {"guitar": (24, .50, -.3, .16), "bass": (32, .66, 0, .04), "tune": (21, .52, .08, .24), "second": (71, .30, -.2, .28),
        "strings": (48, .30, .2, .3), "mandolin": (25, .22, .4, .26), "drums": (0, .20, .1, .1)}
WHOLE = int(round(BARS * 3 * BEAT * RATE))


def play(part):
    program, loud, side, room = BAND[part]
    mid = mido.MidiFile(ticks_per_beat=960)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    chan = 9 if part == "drums" else 0
    track += [mido.MetaMessage("set_tempo", tempo=500000), mido.Message("program_change", channel=chan, program=program)]
    events, now = [], 0
    for at, note, length, vel in parts[part]:
        events += [(at, 1, note, vel), (at + length, 0, note, 0)]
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
    x = Pedalboard([HighpassFilter(35 if part == "bass" else 110), Reverb(room_size=.6, wet_level=room, dry_level=1 - room / 2, width=1)])(x, RATE)
    return x * loud * np.array([[1 - max(0, side)], [1 + min(0, side)]])


mix = sum(play(p) for p in parts)
loop = mix[:, :WHOLE].copy()
loop[:, :mix.shape[1] - WHOLE] += mix[:, WHOLE:]                                  # the last notes ring on over the start
three = np.concatenate([loop] * 3, axis=1).astype(np.float32)                    # settled the same at both ends
three = Pedalboard([LowShelfFilter(160, 1.5), HighShelfFilter(6500, -1.5), Compressor(-20, 2.2, 15, 200)])(three, RATE)
out = three[:, WHOLE:2 * WHOLE]
out = Pedalboard([Limiter(-1.2, 120)])(out / np.abs(out).max() * .92, RATE)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-", "-c:a", "pcm_s16le", sys.argv[1]],
               input=out.T.astype("<f4").tobytes(), check=True)
