#!/usr/bin/env python3
"""Build the two 4.2 s transition music beds + VO mix for the Jingle Bean chapter card.

A: slice of the existing intro theme (1.15-5.35 s) - no new melody, natural phrase ending.
B: a new 4.2 s arrangement built from the same glockenspiel motif (C5-F5-G5-A5-C6 in F major),
   warm soft pad underneath, clean cadence.
Both are ducked under "Part two. Let's take it sentence by sentence." exactly like the intro mix.
"""
import json, os, subprocess, wave
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(BASE, "audio_brand")
SR = 48000
DUR = 4.2
N = int(round(DUR * SR))
VO_AT = 0.22
DUCK_DB = -8.0


def decode(path, ss=None, t=None, mono=False, sr=SR):
    cmd = ["ffmpeg", "-v", "error"]
    if ss is not None:
        cmd += ["-ss", str(ss)]
    cmd += ["-i", path]
    if t is not None:
        cmd += ["-t", str(t)]
    cmd += ["-f", "f32le", "-ar", str(sr), "-ac", "1" if mono else "2", "-"]
    raw = subprocess.run(cmd, stdout=subprocess.PIPE, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    return x if mono else x.reshape(-1, 2)


def save_wav(path, x, sr=SR):
    x = np.clip(x, -1.0, 1.0)
    pcm = (x * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2 if x.ndim == 2 else 1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def fade(x, fin=0.02, fout=0.15):
    y = x.copy()
    a, b = int(fin * SR), int(fout * SR)
    if a:
        if y.ndim == 2:
            y[:a] *= np.linspace(0, 1, a)[:, None] ** 2
        else:
            y[:a] *= np.linspace(0, 1, a) ** 2
    if b:
        if y.ndim == 2:
            y[-b:] *= (np.cos(np.linspace(0, np.pi / 2, b))[:, None] ** 2)
        else:
            y[-b:] *= (np.cos(np.linspace(0, np.pi / 2, b)) ** 2)
    return y


def fit(x):
    if len(x) >= N:
        return x[:N].copy()
    pad = np.zeros((N - len(x),) + x.shape[1:], dtype=np.float32)
    return np.concatenate([x, pad], axis=0)


def rms_db(x):
    return float(20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-12))


def music_a():
    x = decode(os.path.join(AB, "theme_intro.m4a"), ss=1.15, t=DUR)
    x = fit(x)
    return fade(x, 0.02, 0.08)


def bell(freq, decay=1.0, amp=1.0):
    dur = 2.6
    t = np.arange(int(dur * SR)) / SR
    sig = np.zeros_like(t)
    for ratio, a, d in [(1.0, 1.0, 2.0), (2.0, 0.30, 2.9), (3.01, 0.13, 4.0), (4.20, 0.065, 5.2), (5.43, 0.03, 6.5)]:
        sig += a * np.exp(-d * decay * t) * np.sin(2 * np.pi * freq * ratio * t)
    sig *= (1 + 0.015 * np.sin(2 * np.pi * 4.2 * t))
    a_n = int(0.004 * SR)
    sig[:a_n] *= np.linspace(0, 1, a_n) ** 2
    # short fade at the very tail
    fo = int(0.25 * SR)
    sig[-fo:] *= np.cos(np.linspace(0, np.pi / 2, fo)) ** 2
    return sig * amp


def add_at(buf, sig, t0, pan=0.0, gain=1.0):
    i = int(round(t0 * SR))
    n = min(len(sig), len(buf) - i)
    if n <= 0:
        return
    # equal-power pan, pan in [-1, 1]
    ang = (pan + 1) * np.pi / 4
    buf[i:i + n, 0] += sig[:n] * gain * np.cos(ang)
    buf[i:i + n, 1] += sig[:n] * gain * np.sin(ang)


def reverb(x, wet=0.22, seed=7):
    rng = np.random.default_rng(seed)
    ir_len = int(1.6 * SR)
    t = np.arange(ir_len) / SR
    out = x.copy()
    for ch in range(2):
        noise = rng.standard_normal(ir_len)
        # soften the noise IR a bit (simple 6-tap moving average) to avoid hiss
        kernel = np.ones(8) / 8
        noise = np.convolve(noise, kernel, mode="same")
        env = np.exp(-3.8 * t) * (1 - np.exp(-t * 80))
        env[-int(0.2 * SR):] *= np.linspace(1, 0, int(0.2 * SR))
        ir = noise * env
        ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12
        conv = np.convolve(x[:, ch], ir, mode="full")[:len(x)]
        out[:, ch] = x[:, ch] + wet * conv
    return out


def music_b():
    dry = np.zeros((N, 2), dtype=np.float64)
    # same notes as the existing theme opening: C5 - F5 - G5 - A5, answered by C6
    notes = [
        (0.10, 523.25, 0.50, -0.18, 0.95),   # C5
        (0.33, 698.46, 0.72,  0.16, 1.00),   # F5
        (0.55, 783.99, 0.58, -0.10, 1.05),   # G5
        (0.76, 880.00, 0.70,  0.20, 1.00),   # A5
        (1.02, 1046.50, 0.82, 0.00, 0.90),   # C6
        (1.30, 1396.91, 0.20, 0.28, 1.25),   # F6, faint sparkle answer
    ]
    for t0, f, a, pan, dec in notes:
        add_at(dry, bell(f, dec, a).astype(np.float64), t0, pan)

    # warm F-major pad (very low in the mix; gives body under the bells)
    t = np.arange(N) / SR
    env = np.ones(N)
    a_n = int(0.55 * SR)
    env[:a_n] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, a_n))
    r0 = int(2.35 * SR); r1 = int(4.05 * SR)
    env[r0:r1] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, r1 - r0))
    env[r1:] = 0
    pad = np.zeros(N)
    for f, amp in [(174.61, 0.045), (261.63, 0.055), (349.23, 0.060), (440.00, 0.042), (523.25, 0.028)]:
        pad += amp * np.sin(2 * np.pi * f * t + 0.2 * np.sin(2 * np.pi * 0.27 * t))
        pad += amp * 0.45 * np.sin(2 * np.pi * (f * 1.002) * t + 1.1)
    pad *= env
    # gentle stereo spread
    dry[:, 0] += pad * 0.95
    dry[:, 1] += pad * 1.05

    # soft airy swell into the final C6
    rng = np.random.default_rng(11)
    noise = rng.standard_normal(N)
    # cheap band emphasis: high-pass by subtracting a short moving average
    k = 12
    noise = noise - np.convolve(noise, np.ones(k) / k, mode="same")
    sw = np.zeros(N)
    s0, s1, s2 = int(0.70 * SR), int(1.08 * SR), int(1.85 * SR)
    sw[s0:s1] = np.linspace(0, 1, s1 - s0) ** 2
    sw[s1:s2] = np.exp(-np.linspace(0, 5, s2 - s1))
    noise *= sw * 0.018
    dry[:, 0] += noise
    dry[:, 1] += np.roll(noise, 31) * 0.95

    wet = reverb(dry, wet=0.25)
    wet = wet.astype(np.float32)
    return fade(wet, 0.01, 0.25)


def duck_gain(n, t0, t1, depth_db, ramp_dn=0.10, ramp_up=0.32):
    g = np.ones(n, dtype=np.float32)
    d = 10 ** (depth_db / 20)
    i0, i1 = int(t0 * SR), int(t1 * SR)
    a, b = int(ramp_dn * SR), int(ramp_up * SR)
    s = max(0, i0 - a); e = min(n, i1 + b)
    seg = np.ones(e - s, dtype=np.float32)
    x0 = max(s, i0 - a); x1 = min(e, i0)
    if x1 > x0:
        k = np.linspace(0, 1, x1 - x0)
        seg[x0 - s:x1 - s] = 1 - (1 - d) * (0.5 - 0.5 * np.cos(np.pi * k))
    x0 = max(s, i0); x1 = min(e, i1)
    if x1 > x0:
        seg[x0 - s:x1 - s] = d
    x0 = max(s, i1); x1 = min(e, i1 + b)
    if x1 > x0:
        k = np.linspace(0, 1, x1 - x0)
        seg[x0 - s:x1 - s] = d + (1 - d) * (0.5 - 0.5 * np.cos(np.pi * k))
    g[s:e] = seg
    return g


def mix_with_vo(music, vo):
    # match VO peak / RMS to the existing welcome line (peak ~0.65) without touching its dynamics
    vo = vo / (np.max(np.abs(vo)) + 1e-9) * 0.66
    v = np.zeros((N, 2), dtype=np.float32)
    i0 = int(round((VO_AT + 0.0) * SR)) - int(0.0 * SR)
    # part2_vo.mp3 starts at speech onset + a tiny lead; keep it as-is
    v[i0:i0 + len(vo), 0] = vo[:max(0, N - i0)]
    v[i0:i0 + len(vo), 1] = vo[:max(0, N - i0)]
    speech_end = VO_AT + 3.235
    g = duck_gain(N, VO_AT - 0.01, speech_end + 0.04, DUCK_DB)
    m = music * g[:, None]
    out = m + v
    return out, speech_end


def main():
    vo = decode(os.path.join(AB, "part2_vo.mp3"), mono=True)
    a = music_a().astype(np.float32)
    b = music_b().astype(np.float32)
    # level-match B to A by RMS over the body of the track
    ra = 20 * np.log10(np.sqrt(np.mean(a[int(0.3*SR):int(3.2*SR)].astype(np.float64) ** 2)) + 1e-12)
    rb = 20 * np.log10(np.sqrt(np.mean(b[int(0.3*SR):int(3.2*SR)].astype(np.float64) ** 2)) + 1e-12)
    b *= 10 ** ((ra - rb) / 20)
    for tag, m in [("A", a), ("B", b)]:
        save_wav(os.path.join(AB, f"part2_music_{tag}.wav"), m)
        out, speech_end = mix_with_vo(m, vo)
        save_wav(os.path.join(AB, f"part2_mix_{tag}_raw.wav"), out.astype(np.float32))
        print(tag, "music_rms_db", round(rms_db(m), 2), "raw_peak", round(float(np.abs(out).max()), 3), "speech_end", round(speech_end, 3))
    json.dump({"duration": DUR, "vo_at": VO_AT, "duck_db": DUCK_DB,
               "vo_text": "Part two. Let's take it sentence by sentence.",
               "speech_end": round(VO_AT + 3.235, 3)}, open(os.path.join(AB, "part2_transition_meta.json"), "w"), indent=1)

if __name__ == "__main__":
    main()
