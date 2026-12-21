#!/usr/bin/env python3
"""Assemble audio_part2/*.mp3 into part2_master.wav + part2_timeline.json.

Per long sentence:   full English read  ->  Chinese breakdown  ->  key chunk reread
Then:                summary card voice -> "That's all for today's breakdown."
Silence is trimmed from each TTS clip; clips are RMS-matched to the host voice level so
the switch from Part 1 into Part 2 feels seamless.
"""
import json, os, subprocess, wave
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
A2 = os.path.join(BASE, "audio_part2")
SR = 48000
TARGET_RMS_DB = -21.5

LEAD = 0.32            # card appears, then first sentence starts
G_FULL_ZH = 0.34       # full sentence -> Chinese
G_ZH_CHUNK = 0.34      # Chinese -> chunk reread
G_ITEM = 1.02          # chunk -> next sentence
CARD_AHEAD = 0.46      # next card appears this long before its sentence starts
G_LAST_SUMMARY = 1.25  # last chunk -> summary speech
G_SUMMARY_CLOSE = 0.46
TAIL = 0.85


def load(tag):
    path = os.path.join(A2, tag + ".mp3")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def trim_silence(x, thr_db=-44.0, pad=0.035):
    w = int(0.01 * SR)
    n = len(x) // w
    if n == 0:
        return x
    rms = np.sqrt((x[:n * w].reshape(n, w).astype(np.float64) ** 2).mean(axis=1))
    db = 20 * np.log10(rms + 1e-12)
    idx = np.where(db > thr_db)[0]
    if len(idx) == 0:
        return x
    a = max(0, idx[0] * w - int(pad * SR))
    b = min(len(x), (idx[-1] + 1) * w + int(pad * SR))
    y = x[a:b].copy()
    fi, fo = int(0.008 * SR), int(0.015 * SR)
    if len(y) > fi + fo:
        y[:fi] *= np.linspace(0, 1, fi) ** 2
        y[-fo:] *= np.cos(np.linspace(0, np.pi / 2, fo)) ** 2
    return y


def norm(x, target_db=TARGET_RMS_DB):
    rms = float(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-12)
    g = 10 ** ((target_db - 20 * np.log10(rms)) / 20)
    y = x * g
    pk = float(np.abs(y).max())
    if pk > 0.92:
        y *= 0.92 / pk
    return y.astype(np.float32)


def add(buf, x, t):
    i = int(round(t * SR))
    buf[i:i + len(x)] += x


def save_wav(path, x):
    x = np.clip(x, -1.0, 1.0)
    pcm = (x * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def main():
    sc = json.load(open(os.path.join(BASE, "part2_script.json"), encoding="utf-8"))
    clips = {}
    for tag in [f"{i:02d}_{k}" for i in range(1, 11) for k in ("en_full", "zh", "en_chunk")] + ["summary_zh", "closing_en"]:
        raw = load(tag)
        tr = norm(trim_silence(raw))
        clips[tag] = tr
        print(f"{tag:14s} raw={len(raw)/SR:6.2f}  trimmed={len(tr)/SR:6.2f}")
    # layout
    t = LEAD
    segs = []
    items_tl = []
    for it in sc["items"]:
        k = it["id"]
        item = {"id": k, "card": f"part2_cards/card{k:02d}.png"}
        for kind, gap in (("en_full", G_FULL_ZH), ("zh", G_ZH_CHUNK), ("en_chunk", None)):
            tag = f"{k:02d}_{kind}"
            x = clips[tag]
            segs.append((tag, t, t + len(x) / SR))
            item[f"{kind}_start"] = round(t, 4)
            item[f"{kind}_end"] = round(t + len(x) / SR, 4)
            t += len(x) / SR
            if gap is not None:
                t += gap
        if k < len(sc["items"]):
            next_visual = t + CARD_AHEAD
            t += G_ITEM
        items_tl.append(item)
    # summary + closing
    summary_visual = items_tl[-1]["en_chunk_end"] + 0.42
    t = items_tl[-1]["en_chunk_end"] + G_LAST_SUMMARY
    summary_start = t
    x = clips["summary_zh"]; segs.append(("summary_zh", t, t + len(x) / SR)); t += len(x) / SR + G_SUMMARY_CLOSE
    closing_start = t
    x = clips["closing_en"]; segs.append(("closing_en", t, t + len(x) / SR)); t += len(x) / SR
    closing_end = t
    total = t + TAIL
    # make integer frame duration at 30 fps
    frames = int(round(total * 30))
    total_q = frames / 30.0
    n = frames * SR // 30 if frames * SR % 30 == 0 else int(round(total_q * SR))
    buf = np.zeros(n, dtype=np.float32)
    for tag, a, b in segs:
        add(buf, clips[tag], a)
    save_wav(os.path.join(BASE, "part2_master.wav"), buf)

    # fill visual boundaries: each card from visual_start to next visual_start
    for i, it in enumerate(items_tl):
        it["visual_start"] = 0.0 if i == 0 else round(items_tl[i - 1]["en_chunk_end"] + 0.42, 4)
    for i, it in enumerate(items_tl):
        it["visual_end"] = round(items_tl[i + 1]["visual_start"], 4) if i + 1 < len(items_tl) else round(summary_visual, 4)
    tl = {
        "total": round(total_q, 4), "frames": frames, "fps": 30,
        "items": items_tl,
        "summary": {"card": "part2_cards/summary.png", "visual_start": round(summary_visual, 4), "visual_end": round(total_q, 4),
                    "zh_start": round(summary_start, 4), "zh_end": round(summary_start + len(clips["summary_zh"]) / SR, 4),
                    "closing_start": round(closing_start, 4), "closing_end": round(closing_end, 4)},
        "segments": [{"tag": tag, "start": round(a, 4), "end": round(b, 4)} for tag, a, b in segs],
    }
    json.dump(tl, open(os.path.join(BASE, "part2_timeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("PART2 total=%.3fs (%d frames) summary_visual=%.2f closing_end=%.2f" % (total_q, frames, summary_visual, closing_end))
    for it in items_tl:
        print("  %02d card %.2f-%.2f  en %.2f-%.2f  zh %.2f-%.2f  chunk %.2f-%.2f" % (
            it["id"], it["visual_start"], it["visual_end"], it["en_full_start"], it["en_full_end"],
            it["zh_start"], it["zh_end"], it["en_chunk_start"], it["en_chunk_end"]))


if __name__ == "__main__":
    main()
