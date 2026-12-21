#!/usr/bin/env python3
"""Build the cold-open welcome VO from three separately synthesized phrases (Doubao TTS 3.0 团子):
  p1 hook  : episode.json["hook_tts"]（或 hook_en）
  p2 topic : "Today's topic"
  p3 title : episode.json["title_tts"]（或 title_en）

Why three calls: TTS word-alignment collapses numeric tokens ("2027", "twenty-seven")
to ~30 ms, which chopped the line end in earlier versions. Spell numbers as lowercase
words separated by spaces ("twenty seven") in hook_tts/title_tts. This script stitches
the three phrases with short pauses, merges multi-token numbers back into one display
token from hook_en/title_en ("twenty"+"seven?" -> "2027?"), and writes
audio_brand/welcome.mp3 + welcome.meta.json (words in stitched time).

可调参数放在 episode.json（可选）：
  gap1 (默认 0.18), gap2 (默认 0.07), hook_tail (默认 0.045), topic_tail (默认 0.105)
"""
import json, os, re, subprocess
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(BASE, "audio_brand")
SR = 48000


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def load(tag):
    mp3 = os.path.join(AB, f"{tag}.mp3")
    pcm = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                                       stdout=subprocess.PIPE, check=True).stdout, dtype=np.int16).astype(np.float32) / 32768.0
    evs = [json.loads(l) for l in open(os.path.join(AB, f"{tag}.jsonl"), encoding="utf-8") if l.strip()]
    words = [w for e in evs if e.get("event") == "alignment" for w in e["words"]]
    return pcm, words


def map_words(align, display_text):
    """把逐词对齐结果映射到展示文本；数字/符号被拆成多个对齐词时合并回一个展示词。"""
    disp = display_text.split()
    out = []
    j = 0
    for i, dtok in enumerate(disp):
        if j >= len(align):
            raise RuntimeError(f"alignment exhausted at display token {dtok!r}: {disp}")
        if any(ch.isdigit() for ch in dtok):
            if i == len(disp) - 1:
                k = len(align)
            else:
                nxt = norm(disp[i + 1])
                k = j + 1
                while k < len(align) and norm(align[k]["word"]) != nxt:
                    k += 1
                if k >= len(align):
                    raise RuntimeError(f"cannot find next token {disp[i+1]!r} after {dtok!r}")
            group = align[j:k]
            out.append({
                "word": dtok,
                "startTime": group[0]["startTime"],
                "endTime": group[-1]["endTime"],
                "confidence": min(float(w.get("confidence", 0.9)) for w in group),
            })
            j = k
        else:
            w = align[j]
            out.append({
                "word": dtok,
                "startTime": w["startTime"],
                "endTime": w["endTime"],
                "confidence": float(w.get("confidence", 0.9)),
            })
            j += 1
    if j != len(align):
        raise RuntimeError(f"alignment has {len(align)-j} leftover tokens: {align[j:]}")
    return out


def main():
    cfg = json.load(open(os.path.join(BASE, "episode.json"), encoding="utf-8"))
    p1, w1 = load("welcome_p1_hook")
    p2, w2 = load("welcome_p2_topic")
    p3, w3 = load("welcome_p3_title")

    gap1 = float(cfg.get("gap1", 0.18))
    gap2 = float(cfg.get("gap2", 0.07))
    hook_tail = float(cfg.get("hook_tail", 0.045))
    topic_tail = float(cfg.get("topic_tail", 0.105))
    t_hook_cut = min(len(p1) / SR, max(w["endTime"] for w in w1) + hook_tail)
    t_topic_cut = min(len(p2) / SR, max(w["endTime"] for w in w2) + topic_tail)

    O2 = t_hook_cut + gap1
    O3 = O2 + t_topic_cut + gap2
    total = O3 + len(p3) / SR
    out = np.zeros(int(round(total * SR)), dtype=np.float32)
    n1 = int(round(t_hook_cut * SR)); out[:n1] += p1[:n1]

    def fade(x, fi=0.008, fo=0.008):
        x = x.copy(); a = int(fi * SR); b = int(fo * SR)
        x[:a] *= np.linspace(0, 1, a); x[-b:] *= np.linspace(1, 0, b); return x

    n2 = int(round(t_topic_cut * SR)); s2 = int(round(O2 * SR)); out[s2:s2 + n2] += fade(p2[:n2])
    s3 = int(round(O3 * SR)); out[s3:s3 + len(p3)] += p3
    raw = out.astype(np.float32).tobytes()
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-c:a", "libmp3lame", "-b:a", "160k", "-ar", str(SR), "-ac", "1", os.path.join(AB, "welcome.mp3")],
                   input=raw, check=True)

    hook_disp = cfg["hook_en"]
    title_disp = cfg["title_en"]
    words = []
    for w in map_words(w1, hook_disp):
        words.append({"word": w["word"], "startTime": round(w["startTime"], 4), "endTime": round(w["endTime"], 4), "confidence": round(w["confidence"], 3)})
    for w in map_words(w2, "Today's topic"):
        words.append({"word": w["word"], "startTime": round(w["startTime"] + O2, 4), "endTime": round(w["endTime"] + O2, 4), "confidence": round(w["confidence"], 3)})
    for w in map_words(w3, title_disp):
        words.append({"word": w["word"], "startTime": round(w["startTime"] + O3, 4), "endTime": round(w["endTime"] + O3, 4), "confidence": round(w["confidence"], 3)})

    meta = {
        "name": "welcome", "mode": "stitched-3-phrases",
        "text": cfg.get("welcome_voice") or f"{cfg.get('hook_tts', hook_disp)} Today's topic. {cfg.get('title_tts', title_disp)}",
        "offsets": {"hook": 0.0, "topic": round(O2, 4), "title": round(O3, 4)},
        "cut_times": {"hook": round(t_hook_cut, 4), "topic": round(t_topic_cut, 4)},
        "speech_end": round(words[-1]["endTime"], 4), "pcm_end": round(total, 4), "words": words,
    }
    json.dump(meta, open(os.path.join(AB, "welcome.meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("welcome.mp3 total=%.3fs speech_end=%.3fs offsets=%s" % (total, meta["speech_end"], meta["offsets"]))
    for w in words:
        print("  %-10s %6.3f - %6.3f" % (w["word"], w["startTime"], w["endTime"]))


if __name__ == "__main__":
    main()
