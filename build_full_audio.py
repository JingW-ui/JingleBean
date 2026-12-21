#!/usr/bin/env python3
"""Assemble the 10-minute v2 master: Part 1 (intro+read) + 4.2 s Part-2 chapter card + Part 2 (10 breakdowns + recap) + 5 s outro.

All cuts are aligned to the final 30 fps frame boundaries, so audio and video stay in lock-step.
"""
import os, subprocess, wave
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
FPS = 30
P1_FRAMES = 6535              # 0 .. body end (original base4 card_end starts at frame 6535)
TRANS_FRAMES = 126            # 4.2 s
P2_FRAMES = 10956             # from part2_timeline.json
END_FRAMES = 150              # 5.0 s end card
TOTAL_FRAMES = P1_FRAMES + TRANS_FRAMES + P2_FRAMES + END_FRAMES
TOTAL_SAMPLES = TOTAL_FRAMES * SR // FPS
assert TOTAL_FRAMES * SR % FPS == 0, TOTAL_FRAMES


def read_wav(path):
    w = wave.open(path, "rb")
    sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
    assert sr == SR, (path, sr)
    x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    if ch == 2:
        x = x.reshape(-1, 2)
    elif ch == 1:
        x = np.repeat(x[:, None], 2, axis=1)
    else:
        raise ValueError(ch)
    return x


def read_audio_stream(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def fit_samples(x, n):
    if len(x) >= n:
        return x[:n].copy()
    return np.concatenate([x, np.zeros((n - len(x), 2), dtype=np.float32)], axis=0)


def main():
    m2 = read_wav(os.path.join(BASE, "master2.wav"))
    # original body end time in samples (master2 timeline is 48k)
    body_end = int(round(217.822 * SR))
    p1 = fit_samples(m2[:body_end], P1_FRAMES * SR // FPS)
    trans = fit_samples(read_audio_stream(os.path.join(BASE, "audio_brand", "part2_mix_A.wav")), TRANS_FRAMES * SR // FPS)
    p2 = fit_samples(read_wav(os.path.join(BASE, "part2_master.wav")), P2_FRAMES * SR // FPS)
    end = fit_samples(m2[body_end:body_end + 5 * SR], END_FRAMES * SR // FPS)
    out = np.concatenate([p1, trans, p2, end], axis=0)
    assert len(out) == TOTAL_SAMPLES, (len(out), TOTAL_SAMPLES)
    # tiny 6 ms safety fades at the two dry joins (part1->transition, transition->part2) to make sure no click
    def micro_fade_edges(seg, ms=6):
        k = int(SR * ms / 1000)
        seg = seg.copy()
        seg[:k] *= np.linspace(0, 1, k)[:, None] ** 2
        seg[-k:] *= np.cos(np.linspace(0, np.pi / 2, k))[:, None] ** 2
        return seg
    # only touch transition edges (already mostly silent at the end); part1/part2 are independent blocks
    out = np.clip(out, -1.0, 1.0)
    pcm = (out * 32767.0).astype(np.int16)
    path = os.path.join(BASE, "master_full.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("master_full.wav frames=%d samples=%d dur=%.3fs" % (TOTAL_FRAMES, len(out), len(out) / SR))
    print("segment seconds: p1 %.3f trans %.3f p2 %.3f end %.3f" % (
        len(p1) / SR, len(trans) / SR, len(p2) / SR, len(end) / SR))


if __name__ == "__main__":
    main()
