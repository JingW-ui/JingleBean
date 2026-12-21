#!/usr/bin/env python3
"""Jingle Bean podcast — full-episode assembler (template version).

Reads a workspace produced by the pipeline:
  <workdir>/events3.json         {"total": seconds, "events": [[png, t0, t1, cue, tok], ...]}
                                 first event = title card (replaced by intro animation), last = end card
  <workdir>/frames3/*.png        per-word frames + card_end.png
  <workdir>/frames_intro_anim/   f000.png ... animated title card (30 fps)
  <workdir>/master2.wav          mastered voice + brand music bed
and renders the final 1920x1080 MP4 with progress bar, white fades and EBU loudness.

Usage:  python3 assemble_full.py --workdir /path/to/episode-work --out /path/to/final.mp4
"""
import argparse
import json
import os
import subprocess

import numpy as np
from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", default=".")
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", default="frames3")
    ap.add_argument("--events", default="events3.json")
    ap.add_argument("--audio", default="master2.wav")
    ap.add_argument("--intro-frames", default="frames_intro_anim")
    ap.add_argument("--slides", default="slides_full.txt")
    ap.add_argument("--keep-base", action="store_true")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--bar-fps", type=int, default=10)
    ap.add_argument("--rail-x", type=int, default=140)
    ap.add_argument("--rail-y", type=int, default=996)
    ap.add_argument("--rail-w", type=int, default=1640)
    ap.add_argument("--fade-in", type=float, default=0.45)
    ap.add_argument("--fade-out", type=float, default=0.8)
    ap.add_argument("--crf", type=int, default=18)
    a = ap.parse_args()
    wd = os.path.abspath(a.workdir)
    out = os.path.abspath(a.out)

    ev = json.load(open(os.path.join(wd, a.events), encoding="utf-8"))
    total = float(ev["total"])
    events = ev["events"]
    assert events[0][0].startswith("card_") and events[-1][0].startswith("card_")
    first_cue = events[1][1]

    intro = sorted(f for f in os.listdir(os.path.join(wd, a.intro_frames)) if f.endswith(".png"))
    n_intro = len(intro)
    d_frame = 1.0 / a.fps
    settled = os.path.join(a.intro_frames, f"f{n_intro - 30:03d}.png")   # last second is the settled card
    seq = [(os.path.join(a.intro_frames, intro[k]), d_frame) for k in range(n_intro)]
    t = n_intro * d_frame
    hold = first_cue - t
    assert hold > -1e-6, (hold, first_cue)
    if hold > 1e-4:
        seq.append((settled, hold))
        t += hold
    for name, t0, t1, *_ in events[1:-1]:
        assert abs(t0 - t) < 3e-3, ("timeline gap", name, t0, t)
        seq.append((os.path.join(a.frames, name), t1 - t0))
        t = t1
    last = events[-1]
    assert abs(last[1] - t) < 3e-3 and abs(last[2] - total) < 1e-6, (last, t, total)
    seq.append((os.path.join(a.frames, last[0]), last[2] - last[1]))

    lines = []
    for path, dur in seq:
        assert dur > 0.005, (path, dur)
        lines.append(f"file '{path}'")
        lines.append(f"duration {dur:.6f}")
    lines.append(f"file '{seq[-1][0]}'")
    open(os.path.join(wd, a.slides), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"slides={len(seq)} intro_frames={n_intro} first_cue={first_cue} total={total}")

    base = os.path.join(wd, "base_full.mp4")

    def run(cmd):
        print(">>", " ".join(cmd)[:260])
        subprocess.run(cmd, check=True, cwd=wd)

    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", a.slides,
         "-vf", f"fps={a.fps},format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "15", base])

    bar_dir = os.path.join(wd, "frames_bar_full")
    os.makedirs(bar_dir, exist_ok=True)
    for f in os.listdir(bar_dir):
        os.remove(os.path.join(bar_dir, f))
    n_frames = int(round(total * a.bar_fps)) + 1
    for k in range(n_frames):
        w = int(round(a.rail_w * min(k / a.bar_fps / total, 1.0)))
        arr = np.zeros((4, a.rail_w, 4), dtype=np.uint8)
        if w > 0:
            arr[:, :w, :3] = 12
            arr[:, :w, 3] = 255
        Image.fromarray(arr, mode="RGBA").save(os.path.join(bar_dir, f"b{k:05d}.png"), optimize=True)

    fc = (f"[0:v][1:v]overlay=x={a.rail_x}:y={a.rail_y}:format=auto:eof_action=pass,"
          f"fade=t=in:st=0:d={a.fade_in}:color=white,"
          f"fade=t=out:st={total - a.fade_out:.3f}:d={a.fade_out}:color=white[v];"
          f"[2:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]")
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", base,
         "-framerate", str(a.bar_fps), "-i", os.path.join("frames_bar_full", "b%05d.png"), "-i", a.audio,
         "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "slow", "-crf", str(a.crf), "-pix_fmt", "yuv420p", "-r", str(a.fps),
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", "-shortest", out])
    if not a.keep_base:
        os.remove(base)
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size",
                        "-of", "default=noprint_wrappers=1", out], capture_output=True, text=True)
    print(p.stdout.strip())


if __name__ == "__main__":
    main()