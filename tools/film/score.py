"""Original 96 BPM score and cues. Numpy oscillators only. Write stereo PCM for FFmpeg."""

from pathlib import Path
import wave
import numpy as np

sr = 48000
length = 138
bus = np.zeros((length * sr, 2), np.float32)
rng = np.random.default_rng(211)


def add(at, x, pan=0):
    i = round(at * sr)
    if i >= len(bus):
        return
    x = x[: len(bus) - i]
    bus[i : i + len(x)] += x[:, None] * np.sqrt([0.5 - 0.45 * pan, 0.5 + 0.45 * pan])


def seconds(d):
    return np.arange(round(d * sr)) / sr


def env(t, a, d):
    return (1 - np.exp(-t / a)) * np.exp(-t / d) * np.minimum(1, (t[-1] - t) * 12)


def key(at, n, level=0.12, d=2, pan=0, soft=False):
    t = seconds(d)
    f = 440 * 2 ** ((n - 69) / 12)
    p = 2 * np.pi * t * f
    tone = np.sin(p + (0.12 if soft else 0.8) * np.sin(2.002 * p) * np.exp(-t * 8))
    tone += (
        0.31 * np.sin(1.002 * p + 0.15)
        + 0.16 * np.sin(2 * p + 0.1)
        + 0.075 * np.sin(3.003 * p) * np.exp(-4 * t)
    )
    add(at, tone * level * env(t, 0.19 if soft else 0.006, d * 0.34), pan)


def bell(at, n, amp):
    t = seconds(1.6)
    p = 440 * 2 ** ((n - 69) / 12) * np.pi * 2 * t
    add(
        at,
        amp
        * env(t, 0.002, 0.36)
        * (np.sin(p) + 0.41 * np.sin(p * 2.711) * np.exp(-6 * t) + 0.12 * np.sin(4.25 * p)),
        0.27,
    )


def wood(at, hz, vol):
    t = seconds(0.085)
    add(
        at,
        env(t, 0.00025, 0.012)
        * vol
        * (
            np.sin(2 * np.pi * hz * t)
            + 0.62 * np.sin(3.87 * np.pi * hz * t)
            + 0.13 * rng.standard_normal(t.shape)
        ),
        rng.uniform(-0.45, 0.45),
    )


def sweep(at, level):
    t = seconds(0.65)
    noise = rng.standard_normal(t.shape)
    # Two moving averages create a band-limited air sound.
    x = np.convolve(noise, np.ones(20) / 20, 'same') - np.convolve(
        noise, np.ones(86) / 86, 'same'
    )
    a = np.exp(-(((t - 0.34) / 0.15) ** 2))
    add(at - 0.34, x * a * level * (1 - t), -0.65)
    add(at - 0.34, x * a * level * t, 0.65)


def thump(at, level):
    t = seconds(0.37)
    add(
        at,
        np.sin(2 * np.pi * (54 * t + 1.9 * (1 - np.exp(-t * 53))))
        * level
        * env(t, 0.003, 0.077),
    )


# Alternating open voicings leave space for the ticks and presentation beats.
chords = [
    (38, 50, 57, 64, 65, 69),
    (34, 53, 57, 60, 62, 65),
    (41, 48, 55, 57, 60, 64),
    (36, 48, 55, 62, 64, 67),
    (31, 50, 53, 57, 58, 62),
    (34, 50, 53, 60, 65, 69),
    (38, 53, 57, 60, 64, 69),
    (36, 52, 55, 60, 62, 67),
]
progression = [
    0,
    0,
    1,
    1,
    2,
    3,
    3,
    4,
    5,
    2,
    3,
    0,
    0,
    1,
    2,
    3,
    4,
    5,
    0,
    3,
    2,
    1,
    5,
    3,
    0,
    0,
    0,
    4,
    4,
    5,
    0,
    3,
    1,
    2,
    3,
    3,
    4,
    5,
    2,
    3,
    0,
    3,
    4,
    5,
    0,
    3,
    3,
    2,
    2,
]
progression[42:42] = [0, 3, 4, 5, 2, 3]
beat = 0.625
for bar, index in enumerate(progression):
    notes = chords[index]
    time = bar * beat * 4
    quiet = bar in (6, 7, 12, 23, 24, 25, 26, 27, 28, 29, 30, 31, 52, 54)
    intensity = 0.44 if quiet else 1
    for i, n in enumerate(notes[1:]):
        key(time + i * 0.037, n, 0.032 * intensity, 3.7, 0.33 * (-1) ** i, True)
    key(time, notes[0], 0.123 * intensity, 2.8, 0, True)
    if quiet:
        continue
    pattern = ([1, 3, 2, 5], [2, 4, 1, 3], [1, 2, 4, 5], [1, 4, 3, 2])[bar % 4]
    for j, (slot, n) in enumerate(zip([0, 1.5, 2, 3.5], pattern)):
        if j == 3 and bar % 3:
            continue
        key(
            time + beat * slot,
            notes[n],
            (0.108, 0.061, 0.083, 0.046)[j],
            1.41,
            (-1) ** j * 0.27,
        )
    if 8 <= bar < 52:
        thump(time, 0.135)
        thump(time + beat * 2, 0.083)
        for k in (1, 3):
            wood(time + k * beat, 590, 0.035)
        for k in [1, 3, 5, 7]:
            tt = seconds(0.10)
            noise = rng.standard_normal(tt.shape)
            add(
                time + k * beat / 2,
                0.007 * env(tt, 0.003, 0.021) * np.diff(noise, prepend=0),
                0.4,
            )
for at, n in [
    (0, 81),
    (0.63, 76),
    (1.56, 74),
    (4.37, 69),
    (6.25, 72),
    (7.2, 74),
    (10, 76),
    (11.25, 72),
    (20, 77),
    (21.56, 74),
    (23.75, 72),
    (25, 74),
    (25.94, 76),
    (34.55, 72),
    (35, 77),
    (36.25, 81),
    (39.37, 76),
    (40, 74),
    (41.25, 69),
    (42.5, 70),
    (44, 65),
    (50, 69),
    (51.56, 72),
    (52.5, 76),
    (53.44, 72),
    (78.3, 69),
    (79, 72),
    (79.7, 77),
    (84, 76),
    (85.6, 72),
    (88.1, 70),
    (89.37, 74),
    (90.62, 77),
    (96, 72),
    (97.5, 69),
    (101.25, 67),
    (102.5, 72),
    (103.75, 74),
    (111, 72),
    (112.5, 76),
    (113.44, 72),
    (115, 67),
    (117.5, 69),
    (118.13, 72),
    (118.75, 76),
    (120, 77),
]:
    key(at + 15 if at >= 111 else at, n, 0.065, 2.1, 0.15)
bell(2.55, 86, 0.071)
bell(2.665, 86, 0.037)
for at in (
    5.5,
    8.2,
    12,
    19.7,
    27.4,
    34.4,
    41.2,
    55.6,
    60.5,
    69.6,
    74.3,
    83.5,
    93.7,
    101.3,
    109.7,
    114.7,
    124.7,
):
    wood(at, 830, 0.13)
for at in (17.55, 38, 50, 59, 72, 78, 88, 105, 120, 132):
    sweep(at, 0.34)
    thump(at, 0.19)
for i in range(1, 21):
    wood(61 + 8.5 * i / 20, 1220 if i < 8 else 747, 0.104)
for at, n in [
    (19.8, 81),
    (27.5, 69),
    (27.66, 65),
    (34.5, 74),
    (34.65, 81),
    (64.4, 65),
    (69.55, 72),
    (69.7, 77),
    (74.2, 81),
    (109.5, 74),
    (109.65, 81),
    (117.5, 81),
]:
    bell(at + 15 if at >= 109.5 else at, n, 0.066)
for i in range(12):
    wood(94.12 + i * 0.06, 650 + 27 * i, 0.041)
for i in range(3):
    wood(120.9 + i * 0.12, 420 + 70 * i, 0.10)
# Short, stereo room reflections and a dotted eighth echo.
dry = bus.copy()
for delay, gain in [
    (0.027, 0.079),
    (0.063, 0.055),
    (0.093, 0.049),
    (0.15, 0.045),
    (0.46875, 0.103),
    (0.9375, 0.058),
]:
    n = round(delay * sr)
    bus[n:] += dry[:-n, ::-1] * gain
bus[: sr // 15] *= np.linspace(0, 1, sr // 15)[:, None]
bus[-sr * 3 :] *= np.linspace(1, 0, sr * 3)[:, None] ** 1.6
bus = np.tanh(bus * 2) * 0.84
dest = Path(__file__).resolve().parents[2] / 'build' / 'score.wav'
dest.parent.mkdir(exist_ok=True)
with wave.open(str(dest), 'wb') as out:
    out.setparams((2, 2, sr, 0, 'NONE', 'NONE'))
    out.writeframes((bus * 32767).astype('<i2').tobytes())
