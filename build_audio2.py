#!/usr/bin/env python3
"""Assemble paragraph-level TTS clips (audio_para/pXX.mp3) into master2.wav + timeline2.json.

Paragraph-level synthesis keeps natural prosody/pauses inside each paragraph, so no sentence
is cut at its beginning. Word timings from the alignment events are repaired where the
aligner emitted obviously bogus spans (numbers / quote tokens), and sentence ends are snapped
to real pauses measured from the audio energy.
"""
import json
import os
import re
import subprocess
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
PARA = os.path.join(BASE, "audio_para")
SR = 48000

LEAD_IN = 0.20          # silence between the title card end and the first spoken word
GAP_PARA = 1.00
TAIL_KEEP = 0.30
# brand assets: intro/outro music (audio_brand/theme_*.m4a) + voice lines (welcome/outro.mp3)
INTRO_S = 7.5           # cold-open title card length (hook question + today's topic)
WELCOME_AT = 0.28       # welcome VO start (same as the standalone intro clip)
INTRO_MUSIC_AT = 1.25   # 6 s theme enters under the hook and its natural ending lands right as the voice ends
DUCK_INTRO_DB = -8.5    # music level under the welcome line
OUTRO_AT = 0.45         # "See you next time." start after the end card appears
OUTRO_DUR = 5.0         # end card length == outro theme length
DUCK_OUTRO_DB = -7.5    # music level under the outro line


def load_music(name):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(BASE, "audio_brand", name),
                          "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"], stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def fit_len(pcm, n):
    if len(pcm) >= n:
        return pcm[:n].copy()
    return np.concatenate([pcm, np.zeros(n - len(pcm), dtype=np.float32)])


def fade_edges(pcm, fin=0.02, fout=0.25):
    n = len(pcm)
    out = pcm.copy()
    ni, no = int(fin * SR), int(fout * SR)
    if ni:
        out[:ni] *= (np.linspace(0, 1, ni) ** 2).astype(np.float32)
    if no:
        out[-no:] *= (np.cos(np.linspace(0, np.pi / 2, no)) ** 2).astype(np.float32)
    return out


def duck_gain(n, t0, t1, depth_db, ramp_dn=0.10, ramp_up=0.20):
    """Music gain envelope: 1.0 outside [t0,t1], 10**(depth_db/20) inside, cosine ramps."""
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


def decode_mp3(path):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                       stdout=subprocess.PIPE, check=True)
    return np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def pauses(pcm, thr_db=-38.0, min_s=0.08):
    w = int(0.01 * SR)
    n = len(pcm) // w
    rms = np.sqrt((pcm[:n * w].reshape(n, w) ** 2).mean(axis=1))
    db = 20 * np.log10(rms + 1e-9)
    quiet = db < thr_db
    out = []
    i = 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            if (j - i) * 0.01 >= min_s:
                out.append((i * 0.01, j * 0.01))
            i = j
        else:
            i += 1
    return out


def norm_tok(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


def repair_words(raw_words, speech_end):
    ws = [dict(w) for w in raw_words]
    n = len(ws)
    for k, w in enumerate(ws):
        w.setdefault("endTime", None)
    for k, w in enumerate(ws):
        if w["endTime"] is None:
            w["endTime"] = speech_end
        if w["endTime"] - w["startTime"] < 0.06:
            if k > 0:
                w["startTime"] = ws[k - 1]["endTime"]
            if k + 1 < n:
                w["endTime"] = ws[k + 1]["startTime"]
            else:
                w["endTime"] = speech_end
    # keep monotonic
    for k in range(1, n):
        if ws[k]["startTime"] < ws[k - 1]["startTime"]:
            ws[k]["startTime"] = ws[k - 1]["startTime"]
        if ws[k]["endTime"] < ws[k]["startTime"]:
            ws[k]["endTime"] = ws[k]["startTime"]
    return ws


def main():
    sc = json.load(open(os.path.join(BASE, "script.json"), encoding="utf-8"))
    timeline = {"sr": SR, "intro": None, "total": None, "paragraphs": [], "sentences": []}

    # ---- brand lines ----
    brand = {}
    for name in ("welcome", "outro"):
        meta = json.load(open(os.path.join(BASE, "audio_brand", f"{name}.meta.json"), encoding="utf-8"))
        pcm = decode_mp3(os.path.join(BASE, "audio_brand", f"{name}.mp3"))
        speech_end = meta["words"][-1]["endTime"]
        pcm = pcm[: int(round((speech_end + 0.15) * SR))]
        brand[name] = {"pcm": pcm, "speech_end": speech_end, "dur": len(pcm) / SR}
    timeline["intro"] = INTRO_S

    # intro: dry hook voice -> theme music enters at INTRO_MUSIC_AT (ducked under VO, natural ending at ~speech end), then LEAD_IN silence
    intro = np.zeros(int(round((INTRO_S + LEAD_IN) * SR)), dtype=np.float32)
    n_i = int(round(INTRO_S * SR))
    m0 = int(round(INTRO_MUSIC_AT * SR))
    m_intro = fade_edges(fit_len(load_music("theme_intro.m4a"), n_i - m0), fin=0.04, fout=0.25)
    g_intro = duck_gain(n_i, WELCOME_AT - 0.02, WELCOME_AT + brand["welcome"]["speech_end"] + 0.02, DUCK_INTRO_DB)
    intro[m0:n_i] += m_intro * g_intro[m0:n_i]
    w0 = int(round(WELCOME_AT * SR))
    wav = brand["welcome"]["pcm"]
    assert w0 + len(wav) <= n_i, (w0, len(wav), n_i)
    intro[w0: w0 + len(wav)] += wav
    parts = [intro]
    cur = INTRO_S + LEAD_IN
    prev_para = None
    idx = 0

    for p in sc["paragraphs"]:
        pn = p["para"]
        meta = json.load(open(os.path.join(PARA, f"p{pn:02d}.meta.json"), encoding="utf-8"))
        pcm = decode_mp3(os.path.join(PARA, f"p{pn:02d}.mp3"))
        dur_total = len(pcm) / SR
        ps = pauses(pcm)
        # speech end = start of trailing pause (last pause that extends to the file end)
        speech_end = dur_total
        for a, b in ps:
            if b >= dur_total - 0.25:
                speech_end = a
        # trim tail
        keep = min(dur_total, speech_end + TAIL_KEEP)
        pcm = pcm[: int(round(keep * SR))]

        words = repair_words(meta["words"], speech_end)
        # map to sentences (token counts must line up)
        exp = sum(len(s["en"].split()) for s in p["sentences"])
        assert len(words) == exp, (pn, len(words), exp)

        if prev_para is not None:
            parts.append(np.zeros(int(round(GAP_PARA * SR)), dtype=np.float32))
            cur += GAP_PARA
        p_start = cur
        ptr = 0
        sent_infos = []
        for si, s in enumerate(p["sentences"]):
            n = len(s["en"].split())
            seg = words[ptr: ptr + n]
            ptr += n
            idx += 1
            st = seg[0]["startTime"]
            # snap start to the end of the preceding pause if it is close
            for a, b in ps:
                if st - 0.25 <= b <= st + 0.05:
                    st = max(st, b)
                    break
            last_start = seg[-1]["startTime"]
            en_end = seg[-1]["endTime"]
            sent_end = en_end
            if si + 1 < len(p["sentences"]):
                next_start = words[ptr]["startTime"]  # first word of next sentence
            else:
                next_start = keep
            # the real speech end = start of the first pause that begins after the
            # last word started (and before the next sentence starts)
            for a, b in ps:
                if a > last_start + 0.03 and a < next_start + 0.02 and b <= next_start + 0.15:
                    sent_end = a
                    break
            sent_end = max(sent_end, last_start + 0.05)
            sent_infos.append({"idx": idx, "para": pn, "en": s["en"], "zh": s["zh"],
                               "start_para": st, "end_para": sent_end, "words": seg})
        # sanity: sentence ends should be increasing and <= next start
        for k in range(len(sent_infos) - 1):
            if sent_infos[k]["end_para"] > sent_infos[k + 1]["start_para"]:
                sent_infos[k]["end_para"] = sent_infos[k + 1]["start_para"] - 0.05
        sent_infos[-1]["end_para"] = min(sent_infos[-1]["end_para"], keep)

        parts.append(pcm)
        p_end = p_start + len(pcm) / SR
        cur = p_end
        timeline["paragraphs"].append({"para": pn, "start": round(p_start, 3), "end": round(p_end, 3),
                                       "text": " ".join(s["en"] for s in p["sentences"]),
                                       "start_para": 0.0, "end_para": round(len(pcm) / SR, 3)})
        for si in sent_infos:
            abs_words = [{"w": w["word"], "start": round(p_start + w["startTime"], 3),
                          "end": round(p_start + w["endTime"], 3)} for w in si["words"]]
            timeline["sentences"].append({
                "idx": si["idx"], "para": pn, "en": si["en"], "zh": si["zh"],
                "start": round(p_start + si["start_para"], 3), "end": round(p_start + si["end_para"], 3),
                "words": abs_words,
            })
        prev_para = pn
        print(f"p{pn:02d} dur={len(pcm)/SR:6.2f}s  sentences={len(p['sentences'])}  map_ok")

    master = np.concatenate(parts)
    content_end = len(master) / SR
    # ---- end card: "See you next time." ----
    last_sent_end = timeline["sentences"][-1]["end"]
    card_start = round(last_sent_end + 0.53, 3)        # == cues[-1].end + 0.25 in build_cues.py
    if content_end < card_start:
        master = np.concatenate([master, np.zeros(int(round((card_start - content_end) * SR)), dtype=np.float32)])
        content_end = len(master) / SR
    # end card: outro theme (5.0 s, ducked under "See you next time.") + outro VO
    n_o = int(round(OUTRO_DUR * SR))
    card = fade_edges(fit_len(load_music("theme_outro.m4a"), n_o))
    g_outro = duck_gain(n_o, OUTRO_AT - 0.02, OUTRO_AT + brand["outro"]["speech_end"] + 0.02, DUCK_OUTRO_DB)
    card = card * g_outro
    o0 = int(round(OUTRO_AT * SR))
    wav = brand["outro"]["pcm"]
    assert o0 + len(wav) <= len(card), (o0, len(wav), len(card))
    card[o0: o0 + len(wav)] += wav
    master = np.concatenate([master, card])
    cur = len(master) / SR
    timeline["total"] = round(cur, 3)
    timeline["end_card_start"] = card_start
    peak = float(np.max(np.abs(master)))
    print(f"master {len(master)/SR:.3f}s peak {peak:.3f}")
    if peak > 0.98:
        master = master * (0.98 / peak)
    out_wav = os.path.join(BASE, "master2.wav")
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((master * 32767).astype(np.int16).tobytes())
    json.dump(timeline, open(os.path.join(BASE, "timeline2.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("total:", timeline["total"])
    for s in timeline["sentences"]:
        print(f"s{s['idx']:02d} p{s['para']} {s['start']:7.2f} -> {s['end']:7.2f} ({s['end']-s['start']:.2f}s) {s['en'][:44]}")


if __name__ == "__main__":
    main()