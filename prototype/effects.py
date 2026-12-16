#!/usr/bin/env python3
"""
Voice changer effect prototype (Tier 1) for the RP2040 board.

Mirrors the firmware plan on purpose:
  * 16 kHz sample rate, 12-bit ADC samples
  * processed in 128-sample blocks (8 ms each), like the DMA ping-pong buffers
  * integer / fixed-point (Q15) math only, because the Cortex-M0+ has no FPU

Usage:
  python3 effects.py my_voice.wav        # process a recording
  python3 effects.py                     # no file? uses a synthetic test voice
  python3 effects.py --test              # run the known-input tests only

Outputs go in ./out/ : original, echo, robot and pitch WAVs + waveform PNG.
"""
import sys
import os
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

FS = 16_000          # sample rate (Hz)
BLOCK = 128          # samples per buffer -> 8 ms
Q15 = 1 << 15        # fixed-point scale
OUT = "out"


# ---------------------------------------------------------------- helpers
def to_q15(x: float) -> int:
    return int(round(x * (Q15 - 1)))


def sat16(x):
    """Saturate to int16 range (what the firmware does instead of wrapping)."""
    return np.clip(x, -32768, 32767).astype(np.int32)


def load_input(path=None):
    """Return int16 samples at 16 kHz, quantized like a 12-bit ADC."""
    if path:
        fs, x = wavfile.read(path)
        x = x.astype(np.float64)
        if x.ndim > 1:
            x = x.mean(axis=1)
        x /= (np.max(np.abs(x)) + 1e-9)
        if fs != FS:
            from math import gcd
            g = gcd(fs, FS)
            x = resample_poly(x, FS // g, fs // g)
    else:
        x = synthetic_voice()
    x = 0.9 * x / (np.max(np.abs(x)) + 1e-9)
    # 12-bit ADC: 4096 levels centered on mid-supply (1.65 V), then shift to int16
    adc = np.clip(np.round((x + 1) * 2047.5), 0, 4095).astype(np.int32)
    return ((adc - 2048) << 4).astype(np.int32)       # 12-bit -> int16 range


def synthetic_voice(seconds=2.5):
    """Vowel-ish test signal: gliding pitch with harmonics and syllable envelope."""
    t = np.arange(int(seconds * FS)) / FS
    f0 = 140 + 40 * np.sin(2 * np.pi * 0.7 * t)
    phase = 2 * np.pi * np.cumsum(f0) / FS
    x = sum((0.8 ** k) * np.sin(k * phase) for k in range(1, 12))
    env = np.clip(np.sin(2 * np.pi * 2.0 * t), 0, None) ** 0.6
    return x * env


def blocks(n):
    for i in range(0, n, BLOCK):
        yield i, min(i + BLOCK, n)


# ---------------------------------------------------------------- effects
def echo(x, delay_ms=300, gain=0.5):
    """y[n] = x[n] + g * y[n-D]   (feedback echo, circular buffer in firmware)
    Delay line: 0.3 s * 16000 * 2 bytes = 9.6 KB of RAM."""
    D = int(FS * delay_ms / 1000)
    g = to_q15(gain)
    y = np.zeros(len(x) + D * 3, dtype=np.int32)
    xp = np.concatenate([x, np.zeros(D * 3, dtype=np.int32)])
    for a, b in blocks(len(xp)):          # D > BLOCK, so each block only reads old output
        past = y[a - D:b - D] if a >= D else np.concatenate(
            [np.zeros(D - a, np.int32), y[0:max(0, b - D)]])[: b - a]
        y[a:b] = sat16(xp[a:b] + ((g * past) >> 15))
    return y


def robot(x, carrier_hz=50):
    """Ring modulation: y = x * sin(2*pi*fc*t), using a 256-entry Q15 sine table
    and a 32-bit phase accumulator (exactly how the firmware will do it)."""
    lut = np.round(np.sin(2 * np.pi * np.arange(256) / 256) * (Q15 - 1)).astype(np.int64)
    step = int(round(carrier_hz / FS * 2**32))
    y = np.empty_like(x)
    phase = 0
    for a, b in blocks(len(x)):
        n = b - a
        ph = (phase + step * np.arange(n, dtype=np.uint64)) & 0xFFFFFFFF
        idx = (ph >> 24).astype(np.int64)
        y[a:b] = sat16((x[a:b].astype(np.int64) * lut[idx]) >> 15)
        phase = (phase + step * n) & 0xFFFFFFFF
    return y


def pitch(x, semitones=5, window_ms=40):
    """Delay-line pitch shifter: two read taps sweep through a short buffer,
    crossfaded with triangle windows. Works sample-by-sample, so it can run live."""
    W = int(FS * window_ms / 1000)
    rate = 2 ** (semitones / 12)
    step = 1.0 - rate                      # how fast the delay changes per sample
    buf = np.zeros(W, dtype=np.int32)
    y = np.empty_like(x)
    w = 0
    d = 0.0
    for n in range(len(x)):
        buf[w] = x[n]
        acc = 0
        for off in (0.0, W / 2):
            dd = (d + off) % W
            g = 1.0 - abs(2.0 * dd / W - 1.0)      # triangle: 0 at the seam
            i = int(dd)
            frac = dd - i
            s0 = buf[(w - i) % W]
            s1 = buf[(w - i - 1) % W]
            acc += g * (s0 + frac * (s1 - s0))
        y[n] = acc
        d = (d + step) % W
        w = (w + 1) % W
    return sat16(y)


# ---------------------------------------------------------------- tests
def run_tests():
    ok = True
    # 1) Echo impulse response: impulse at 0 -> echo of 0.5 at D, 0.25 at 2D
    imp = np.zeros(FS, np.int32); imp[0] = 16000
    y = echo(imp, 300, 0.5)
    D = int(FS * 0.3)
    r1, r2 = y[D] / 16000, y[2 * D] / 16000
    p = abs(r1 - 0.5) < 0.01 and abs(r2 - 0.25) < 0.01
    print(f"[{'PASS' if p else 'FAIL'}] echo impulse: tap1={r1:.3f} (want 0.5), tap2={r2:.3f} (want 0.25) at D={D} samples")
    ok &= p

    # 2) Ring mod of a 1 kHz tone by 50 Hz -> energy at 950 and 1050 Hz, not 1000
    t = np.arange(FS) / FS
    tone = (np.sin(2 * np.pi * 1000 * t) * 16000).astype(np.int32)
    Y = np.abs(np.fft.rfft(robot(tone, 50)))
    f = np.fft.rfftfreq(FS, 1 / FS)
    top = sorted(int(v) for v in f[np.argsort(Y)[-2:]].round())
    p = top == [950.0, 1050.0]
    print(f"[{'PASS' if p else 'FAIL'}] robot sidebands: peaks at {top} Hz (want [950, 1050])")
    ok &= p

    # 3) Pitch +12 semitones should roughly double a 200 Hz tone
    tone = (np.sin(2 * np.pi * 200 * t[: FS // 2]) * 16000).astype(np.int32)
    Y = np.abs(np.fft.rfft(pitch(tone, 12)))
    f = np.fft.rfftfreq(len(tone), 1 / FS)
    pk = f[np.argmax(Y)]
    p = abs(pk - 400) < 15
    print(f"[{'PASS' if p else 'FAIL'}] pitch +12 st: 200 Hz -> {pk:.0f} Hz (want ~400)")
    ok &= p

    # 4) No overflow wrap: max-level input stays inside int16
    loud = np.full(FS, 32767, np.int32)
    p = echo(loud).max() <= 32767 and echo(loud).min() >= -32768
    print(f"[{'PASS' if p else 'FAIL'}] saturation: loud echo stays in int16 (no wraparound clicks)")
    ok &= p

    lat = BLOCK / FS * 1000
    print(f"\nLatency budget: 1 block in + 1 block processing + 1 block out = {3*lat:.0f} ms (target 20-30 ms)")
    return ok


# ---------------------------------------------------------------- main
def save(name, y):
    wavfile.write(os.path.join(OUT, name), FS, sat16(y).astype(np.int16))


def plot(x, results):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(len(results) + 1, 1, figsize=(11, 2.1 * (len(results) + 1)),
                             sharex=True, facecolor="#0f1115")
    rows = [("Original (16 kHz, 12-bit)", x, "#8b93a7")] + results
    for ax, (title, y, c) in zip(axes, rows):
        t = np.arange(len(y)) / FS
        ax.plot(t, y / 32768, color=c, lw=0.6)
        ax.set_facecolor("#0f1115")
        ax.set_title(title, color="#e8eaf0", loc="left", fontsize=11)
        ax.set_ylim(-1.05, 1.05)
        ax.tick_params(colors="#8b93a7")
        for s in ax.spines.values():
            s.set_color("#2a2f3a")
    axes[-1].set_xlabel("time (s)", color="#8b93a7")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "waveforms.png"), dpi=150, facecolor=fig.get_facecolor())


def main():
    if "--test" in sys.argv:
        sys.exit(0 if run_tests() else 1)
    os.makedirs(OUT, exist_ok=True)
    path = next((a for a in sys.argv[1:] if not a.startswith("-")), None)
    x = load_input(path)
    print(f"Input: {path or 'synthetic test voice'} -> {len(x)} samples, {len(x)/FS:.2f} s, "
          f"{(len(x)+BLOCK-1)//BLOCK} blocks of {BLOCK}")
    e, r, p = echo(x), robot(x), pitch(x, 5)
    save("original.wav", x); save("echo.wav", e); save("robot.wav", r); save("pitch_up.wav", p)
    plot(x, [("Echo (300 ms, gain 0.5)", e, "#5eead4"),
             ("Robot (50 Hz ring mod)", r, "#fbbf24"),
             ("Pitch shift (+5 semitones)", p, "#f472b6")])
    print(f"Wrote WAVs and waveforms.png to ./{OUT}/\n")
    run_tests()


if __name__ == "__main__":
    main()
