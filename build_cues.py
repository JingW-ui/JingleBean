#!/usr/bin/env python3
"""Build subtitle cues (<=10 English words each, bottom bilingual) from timeline2 + chunks.json."""
import json
import os

from zhutil import clean_zh

BASE = os.path.dirname(os.path.abspath(__file__))


def ts_srt(x):
    h = int(x // 3600); m = int(x % 3600 // 60); s = x % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"


def main():
    tl = json.load(open(os.path.join(BASE, "timeline2.json"), encoding="utf-8"))
    spec = json.load(open(os.path.join(BASE, "chunks.json"), encoding="utf-8"))
    cues = []
    for s in tl["sentences"]:
        toks = s["en"].split()
        ws = s["words"]
        assert len(toks) == len(ws), (s["idx"], len(toks), len(ws))
        ch = spec[str(s["idx"])]
        row = []
        for k, (a, b, zh) in enumerate(ch):
            zh = clean_zh(zh)          # no punctuation in Chinese subtitles (in-line -> space, final -> removed)
            en = " ".join(toks[a:b + 1])
            if k == 0:
                st = max(ws[a]["start"] - 0.10, s["start"] - 0.12)
            else:
                st = ws[a]["start"] - 0.05
            row.append({"sent": s["idx"], "para": s["para"], "en": en, "zh": zh,
                        "nwords": b - a + 1, "start": round(st, 3), "end": None, "w0": a, "w1": b})
        for k in range(len(row) - 1):
            row[k]["end"] = round(row[k + 1]["start"] - 0.03, 3)
        row[-1]["end"] = round(s["end"] + 0.28, 3)
        cues.extend(row)
    # fix overlaps at sentence boundaries (next sentence cue starts before prev end)
    for k in range(len(cues) - 1):
        if cues[k]["end"] > cues[k + 1]["start"] - 0.02:
            cues[k]["end"] = round(cues[k + 1]["start"] - 0.03, 3)
    for i, c in enumerate(cues):
        c["idx"] = i + 1
        c["dur"] = round(c["end"] - c["start"], 3)
    tl["cues"] = cues
    # frames timeline: title card -> cues -> end card
    end_card_start = round(cues[-1]["end"] + 0.25, 3)
    tl["end_card_start"] = end_card_start
    json.dump(tl, open(os.path.join(BASE, "timeline2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # SRT
    lines = []
    for c in cues:
        lines.append(f"{c['idx']}\n{ts_srt(c['start'])} --> {ts_srt(c['end'])}\n{c['zh']}\n{c['en']}\n")
    srt = os.path.join(os.path.dirname(BASE), "2027温柔重启-podcast-中英字幕.srt")
    open(srt, "w", encoding="utf-8").write("\n".join(lines))
    print("cues:", len(cues), "srt:", srt)
    durs = [c["dur"] for c in cues]
    print("cue dur min/avg/max: %.2f / %.2f / %.2f  (total speech %.1fs)" % (min(durs), sum(durs) / len(durs), max(durs), sum(durs)))
    print("density: %.1f cues/min" % (len(cues) / (tl["total"] / 60)))
    for c in cues:
        print(f"{c['idx']:2d} s{c['sent']:02d} [{c['start']:6.2f}-{c['end']:6.2f}] {c['dur']:4.2f}s {c['nwords']:2d}w  {c['en'][:60]:60s} | {c['zh']}")


if __name__ == "__main__":
    main()