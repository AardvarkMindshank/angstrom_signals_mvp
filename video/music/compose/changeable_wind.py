"""🎵 "Changeable Wind": MarketNavi's own music for changeable weather (28 Dec 2026).

YouTube blocked the day's Short for "3-Cloudy", a free Pixabay track its composer had registered with Content ID, as it did for the fair-weather
track on 25 December. This one keeps the feel Angus chose (a mellow lo-fi beat, 90 beats a minute, deep bass, warm chords, a soft snare) with its own
chords and tune. Drums, bass and pad are made here from sine waves and noise; the electric piano and vibraphone are FluidR3 (Frank Wen, MIT licence).
So no one else can register or claim it. F major, 40 bars, loops without a gap.

    apt-get install fluidsynth fluid-soundfont-gm; pip install mido pedalboard scipy
    python video/music/compose/changeable_wind.py <out.wav>
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import mido
import numpy as np
from pedalboard import Chorus, Compressor, Delay, HighpassFilter, Limiter, LowpassFilter, Pedalboard, PeakFilter, Reverb
from scipy.signal import butter, sosfilt

FONT, RATE, BPM = "/usr/share/sounds/sf2/FluidR3_GM.sf2", 44100, 90
BEAT, SWING = 60 / BPM, .10                       # off-beat sixteenths and hats land a little late
rng = np.random.default_rng(28)

# (bass note, electric piano chord)
F9, Am7, Dm9, C9, Bb9, Gm9, Csus = ((29, (57, 60, 64, 67)), (33, (55, 60, 64, 67)), (38, (53, 60, 64, 65)), (36, (55, 58, 62, 64)),
                                    (34, (53, 57, 60, 62)), (31, (53, 58, 62, 69)), (36, (53, 58, 60, 67)))
A = [F9, Am7, Dm9, C9, F9, Am7, Bb9, Csus]
B = [Bb9, C9, Am7, Dm9, Gm9, Am7, Bb9, Csus]
# The tune: (beat in the bar, note, beats). Few notes, with room for the speaker.
HOOK = [[(.5, 72, .5), (1, 74, .5), (1.75, 77, 1.25)], [(.5, 76, .75), (1.5, 72, 1.5)], [(.5, 72, .5), (1, 74, .5), (1.75, 77, .75), (2.75, 79, 1)], [(.5, 76, 2)],
        [(.5, 72, .5), (1, 74, .5), (1.75, 77, 1.25)], [(.5, 79, .75), (1.5, 76, 1.5)], [(.5, 74, .75), (1.5, 72, .5), (2.25, 69, 1.5)], [(.5, 67, 2.5)]]
RISE = [[(0, 81, 1), (1.5, 79, .5), (2.25, 77, 1.5)], [(.5, 79, 1.5), (2.5, 76, 1)], [(0, 76, 1), (1.5, 74, .5), (2.25, 72, 1.5)], [(.5, 69, 2)],
        [(0, 74, 1), (1.5, 77, .5), (2.25, 81, 1.5)], [(.5, 79, 1.5), (2.5, 76, 1)], [(.5, 77, .75), (1.5, 74, .5), (2.25, 72, 1.5)], [(.5, 67, 2)]]
FORM = [("in", A[:4], None), ("a1", A, HOOK), ("b1", B, RISE), ("a2", A, HOOK), ("b2", B, RISE), ("out", A[4:], None)]
BARS = sum(len(c) for _, c, _ in FORM)
WHOLE = int(round(BARS * 4 * BEAT * RATE))
N = WHOLE + 6 * RATE
kicks, tracks = [], {k: np.zeros(N, np.float32) for k in ("kick", "snare", "hat", "bass")}
notes = {"piano": [], "vibes": []}
pads = np.zeros((2, N), np.float32)


def band(x, low=None, high=None, order=2):
    if low:
        x = sosfilt(butter(order, low, "high", fs=RATE, output="sos"), x)
    return sosfilt(butter(order, high, "low", fs=RATE, output="sos"), x) if high else x


def put(track, at, sound, loud=1.0):
    i = int(max(0, at) * RATE)
    n = min(len(sound), N - i)
    tracks[track][i:i + n] += (sound[:n] * loud).astype(np.float32)


def secs(x):
    return np.arange(int(x * RATE)) / RATE


t = secs(.42)
KICK = np.sin(2 * np.pi * (47 * t + 95 * .035 * (1 - np.exp(-t / .035)))) * np.exp(-t / .13) * np.minimum(1, t / .002)
t = secs(.30)
SNARES = [band(rng.standard_normal(len(t)), 900, 5200) * np.exp(-t / .075) * .5 + np.sin(2 * np.pi * 186 * t) * np.exp(-t / .05) * .45 for _ in range(4)]
t = secs(.07)
HATS = [band(rng.standard_normal(len(t)), 6500, 10500) * np.exp(-t / .016) for _ in range(6)]


def sub(note, length):
    t = secs(length)
    f = 440 * 2 ** ((note - 69) / 12)
    x = np.sin(2 * np.pi * f * t) + .22 * np.sin(4 * np.pi * f * t) + .06 * np.sin(6 * np.pi * f * t)
    return np.tanh(1.25 * x) * np.minimum(1, t / .012) * np.exp(-t / 2.2) * np.minimum(1, (length - t) / .05)


def warm(chord, at, length):
    """A soft pad: two slightly detuned saws a note, left and right, everything above 750 Hz taken off."""
    t = secs(length + .8)
    env = np.minimum(1, t / .5) * np.minimum(1, np.maximum(0, (length + .8 - t) / .8))
    i = int(at * RATE)
    n = min(len(t), N - i)
    for side in (0, 1):
        x = np.zeros(len(t))
        for note in chord:
            for cents in (-7, 6):
                f = 440 * 2 ** ((note - 12 - 69 + (cents + 3 * side) / 100) / 12)
                x += 2 * ((f * t + rng.random()) % 1) - 1
        pads[side, i:i + n] += (band(x, 130, 750) * env)[:n].astype(np.float32)


bar = 0
for name, chords, tune in FORM:
    edge, lift = name in ("in", "out"), name.startswith("b")
    for b, (low, chord) in enumerate(chords):
        t0 = (bar + b) * 4 * BEAT
        last = b == len(chords) - 1
        hits = [(0, 1), (2.5, .82)] + ([(1.75, .55)] if b % 2 else []) + ([(3.75 + SWING, .5)] if b % 4 == 3 and not edge else [])
        for at, loud in hits[:1 if name == "in" and b < 2 else None]:
            put("kick", t0 + at * BEAT, KICK, loud)
            kicks.append((t0 + at * BEAT, loud))
        if not (name == "in" and b < 2):
            for at in (1, 3):
                put("snare", t0 + at * BEAT + .008, SNARES[rng.integers(4)], .95 + .1 * rng.random())
            if last and not edge:
                put("snare", t0 + (3.5 + SWING) * BEAT, SNARES[0], .35)
        for i in range(8):
            at = i / 2 + (SWING if i % 2 else 0)
            put("hat", t0 + at * BEAT + rng.normal(0, .004), HATS[rng.integers(6)], (.42 if i % 2 else .7) * (.8 + .4 * rng.random()))
        for at, length, loud in ((0, 1.6, 1), (2.5, 1.35, .85)):
            put("bass", t0 + at * BEAT, sub(low, length * BEAT), loud)
        warm(chord, t0, 4 * BEAT)
        for at, length, loud in ((0, 1.9, 66), (2.5 + SWING / 2, 1.3, 54)):
            for k, note in enumerate(chord):                                            # rolled a little, like a hand on the keys
                notes["piano"].append((t0 + at * BEAT + .014 * k, note, length * BEAT, loud + int(rng.integers(-4, 5))))
        for at, note, length in tune[b] if tune else ():
            late = SWING if (at * 4) % 2 else 0
            notes["vibes"].append((t0 + (at + late) * BEAT + abs(rng.normal(0, .006)), note, length * BEAT, 72 + 6 * lift + int(rng.integers(-5, 6))))
    bar += len(chords)
assert bar == BARS == 40, bar


def play(part, program):
    mid, track = mido.MidiFile(ticks_per_beat=960), mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=500000))                        # 1920 ticks a second
    track.append(mido.Message("program_change", channel=0, program=program))
    steps, now = [], 0
    for at, note, length, vel in notes[part]:
        steps += [(at, 1, note, vel), (at + length, 0, note, 0)]
    for at, on, note, vel in sorted(steps):
        tick = int(at * 1920)
        track.append(mido.Message("note_on" if on else "note_off", note=note, velocity=vel, time=max(0, tick - now)))
        now = max(now, tick)
    with tempfile.TemporaryDirectory() as d:
        mid.save(f"{d}/p.mid")
        subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.6", "-R", "0", "-C", "0", "-r", str(RATE), "-T", "raw", "-O", "float", "-F", f"{d}/p.raw", FONT,
                        f"{d}/p.mid"], check=True, capture_output=True)
        x = np.fromfile(f"{d}/p.raw", np.float32).reshape(-1, 2).T
    return np.pad(x, ((0, 0), (0, max(0, N - x.shape[1]))))[:, :N].copy()


def level(x, to):
    return x / (np.sqrt((x ** 2).mean()) + 1e-9) * to


def fx(x, *chain):
    x = np.ascontiguousarray(np.atleast_2d(x) if x.ndim == 2 else np.stack([x, x]), np.float32)
    return Pedalboard(list(chain))(x, RATE)


duck = np.ones(N, np.float32)                                                         # everything soft breathes with the kick
t = secs(.34)
dip = 1 - .5 * np.exp(-t / .11)
for at, loud in kicks:
    i = int(at * RATE)
    n = min(len(dip), N - i)
    duck[i:i + n] = np.minimum(duck[i:i + n], 1 - (1 - dip[:n]) * loud)
wobble = 1 + .10 * np.sin(2 * np.pi * 4.2 * np.arange(N) / RATE)
piano = fx(play("piano", 4), HighpassFilter(140), PeakFilter(1300, 7, .7), LowpassFilter(4200), Chorus(rate_hz=.6, depth=.18, mix=.35), Reverb(room_size=.45, wet_level=.16, dry_level=.9))
piano = piano * np.stack([wobble, 2 - wobble])
vibes = fx(play("vibes", 11), HighpassFilter(250), PeakFilter(1500, 4, .7), LowpassFilter(4500), Delay(delay_seconds=.75 * BEAT, feedback=.28, mix=.22), Reverb(room_size=.6, wet_level=.22, dry_level=.85))
mix = (level(tracks["bass"][None], .125)[0] * duck + level(tracks["kick"][None], .068)[0])[None] * np.ones((2, 1), np.float32)
mix = mix + fx(level(tracks["snare"], .028), LowpassFilter(5000), Reverb(room_size=.35, wet_level=.18, dry_level=.9))
mix = mix + fx(level(tracks["hat"], .0065), LowpassFilter(9000)) * np.array([[.8], [1.1]], np.float32)
mix = mix + (level(piano, .066) + level(fx(pads, Reverb(room_size=.6, wet_level=.2, dry_level=.85)), .036)) * duck + level(vibes, .044)
loop = mix[:, :WHOLE].copy()
loop[:, :N - WHOLE] += mix[:, WHOLE:]                                                 # what still rings plays into the next round
two = Pedalboard([PeakFilter(320, -1.5, .8), LowpassFilter(9500), Compressor(-18, 2, 15, 180)])(np.concatenate([loop, loop], axis=1).astype(np.float32), RATE)
loop = two[:, WHOLE:]
loop = Pedalboard([Limiter(-1.5)])(loop / np.abs(loop).max() * 1.15, RATE) * .89                      # room for the MP3
out = Path(sys.argv[1] if len(sys.argv) > 1 else "changeable_wind.wav")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-", str(out)],
               input=np.ascontiguousarray(loop.T.astype(np.float32)).tobytes(), check=True)
print(f"{out}: {WHOLE / RATE:.1f} s")
