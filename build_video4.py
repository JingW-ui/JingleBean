#!/usr/bin/env python3
"""Assemble the full episode (v8): cold-open animated intro (frames_intro_anim, intro_dur: hook + today's topic) + karaoke word frames (frames3)
+ static end card (5 s) + progress bar overlay + brand music/voice + loudness -> final MP4."""
import json
import os
import subprocess

import numpy as np
from PIL import Image

BASE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
INTRO_FPS = 30
RAIL_X0, RAIL_Y, RAIL_W = 140, 996, 1640
OUT = os.path.join(os.path.dirname(BASE), "2027温柔重启-podcast-中英字幕.mp4")


def run(cmd):
    print(">>", " ".join(cmd)[:400])
    subprocess.run(cmd, check=True, cwd=BASE)


def main():
    ev = json.load(open(os.path.join(BASE, "events3.json"), encoding="utf-8"))
    total = ev["total"]
    events = ev["events"]
    assert events[0][0] == "card_title.png" and events[-1][0] == "card_end.png"
    first_cue = events[1][1]
    ia = json.load(open(os.path.join(BASE, "intro_anim.json"), encoding="utf-8"))
    n_intro = int(ia["frames"])         # cold-open animated title card (30 fps), intro_dur * 30
    settled = "frames_intro_anim/" + ia["settled_frame"]   # fully settled card, same as frames3/card_title.png
    d_frame = 1.0 / INTRO_FPS

    seq = []                            # (path, duration)
    for k in range(n_intro):
        seq.append((f"frames_intro_anim/f{k:03d}.png", d_frame))
    t = n_intro * d_frame
    hold = first_cue - t
    assert hold >= -1e-6, (hold, first_cue)
    if hold > 1e-4:
        seq.append((settled, hold))                        # settled card, held until cue 1
        t += hold
    for name, t0, t1, _, _ in events[1:-1]:
        assert abs(t0 - t) < 2e-3, (name, t0, t, t0 - t)
        seq.append((f"frames3/{name}", t1 - t0))
        t = t1
    last = events[-1]
    assert abs(last[1] - t) < 2e-3 and abs(last[2] - total) < 1e-6, (last, t, total)
    seq.append((f"frames3/{last[0]}", last[2] - last[1]))

    lines = []
    for path, dur in seq:
        assert dur > 0.01, (path, dur)
        lines.append(f"file '{path}'")
        lines.append(f"duration {dur:.6f}")
    lines.append(f"file '{seq[-1][0]}'")
    with open(os.path.join(BASE, "slides4.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("slides:", len(seq), "first_cue:", first_cue, "total:", total)

    # 1) slideshow -> base video
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", "slides4.txt", "-vf", f"fps={FPS},format=yuv420p",
         "-c:v", "libx264", "-preset", "fast", "-crf", "15", "base4.mp4"])

    # 2) progress-bar overlay frames (1640x4 RGBA, 10 fps)
    BAR_FPS = 10
    bar_dir = os.path.join(BASE, "frames_bar4")
    os.makedirs(bar_dir, exist_ok=True)
    for f in os.listdir(bar_dir):
        os.remove(os.path.join(bar_dir, f))
    n_frames = int(round(total * BAR_FPS)) + 1
    for k in range(n_frames):
        tt = k / BAR_FPS
        w = int(round(RAIL_W * min(tt / total, 1.0)))
        arr = np.zeros((4, RAIL_W, 4), dtype=np.uint8)
        if w > 0:
            arr[:, :w, :3] = 12
            arr[:, :w, 3] = 255
        Image.fromarray(arr, mode="RGBA").save(os.path.join(bar_dir, f"b{k:05d}.png"), optimize=True)
    print("bar frames:", n_frames)

    # 3) overlay bar + fades + loudnorm audio -> final
    fc = (
        f"[0:v][1:v]overlay=x={RAIL_X0}:y={RAIL_Y}:format=auto:eof_action=pass,"
        f"fade=t=in:st=0:d=0.30:color=white,"
        f"fade=t=out:st={total - 0.8:.3f}:d=0.8:color=white[v];"
        f"[2:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]"
    )
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-i", "base4.mp4",
         "-framerate", str(BAR_FPS), "-i", "frames_bar4/b%05d.png",
         "-i", "master2.wav",
         "-filter_complex", fc,
         "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", "-shortest", OUT])
    print("final:", OUT)
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration,size,bit_rate:stream=codec_name,width,height,r_frame_rate,channels,sample_rate",
                        "-of", "default=noprint_wrappers=1", OUT], capture_output=True, text=True)
    print(p.stdout)


if __name__ == "__main__":
    main()