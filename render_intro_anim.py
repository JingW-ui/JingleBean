#!/usr/bin/env python3
"""Render the cold-open animated intro (7.0 s, 30 fps) for Jingle Bean.

All timings come from the TTS word alignment of audio_brand/welcome.mp3 (see intro_card.compute_timings):
  "Do you really need a whole new you in 2027?"  -> italic hook line writes itself word by word
  "Today's topic:"                               -> green TODAY'S TOPIC label + rules
  "A Softer Start to the 2027 Reset"             -> big title cascades word by word, Chinese title follows
The brand is shown in the header lockup (never spoken).
"""
import json
import math
import os
import shutil

import numpy as np
from PIL import Image, ImageChops

import intro_card as IC

BASE = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(BASE, "frames_intro_anim")
FPS = 30


def main():
    cfg = json.load(open(os.path.join(BASE, "episode.json"), encoding="utf-8"))
    meta = json.load(open(os.path.join(BASE, "audio_brand", "welcome.meta.json"), encoding="utf-8"))
    lay = IC.Layout(cfg)
    tm = IC.compute_timings(meta["words"], cfg["welcome_at"], lay)
    if os.path.isdir(FRAMES):
        shutil.rmtree(FRAMES)
    os.makedirs(FRAMES)
    DUR = float(cfg["intro_dur"])
    n = int(round(DUR * FPS))
    for f in range(n):
        IC.render_frame(cfg, lay, tm, f / FPS).save(os.path.join(FRAMES, f"f{f:03d}.png"), optimize=True)
    k = int(math.ceil(tm["settle_t"] * FPS))
    json.dump({"intro_dur": DUR, "frames": n, "fps": FPS, "settle_t": tm["settle_t"], "settled_frame": f"f{k:03d}.png", "timings": {kk: (round(v, 3) if isinstance(v, float) else [round(x, 3) for x in v]) for kk, v in tm.items()}}, open(os.path.join(BASE, "intro_anim.json"), "w", encoding="utf-8"), indent=1)
    print("rendered", n, "frames ->", FRAMES, "| settle_t %.3f -> settled frame f%03d (t=%.3f)" % (tm["settle_t"], k, k / FPS))
    ref = Image.open(os.path.join(BASE, "frames3", "card_title.png")).convert("RGB")
    got = Image.open(os.path.join(FRAMES, f"f{k:03d}.png")).convert("RGB")
    diff = np.asarray(ImageChops.difference(ref, got))
    print("settled f%03d vs card_title.png: mean abs diff %.4f max %d" % (k, float(diff.mean()), int(diff.max())))


if __name__ == "__main__":
    main()
