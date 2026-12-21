#!/usr/bin/env python3
"""Turn part2_cards + part2_timeline.json into a 30 fps Part-2 base video (no progress bar)."""
import json, os, subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
FPS = 30


def main():
    tl = json.load(open(os.path.join(BASE, "part2_timeline.json"), encoding="utf-8"))
    total_frames = tl["frames"]
    segs = [(it["card"], it["visual_start"], it["visual_end"]) for it in tl["items"]]
    s = tl["summary"]
    segs.append((s["card"], s["visual_start"], s["visual_end"]))
    # frame-quantised durations (last visual_end is total)
    bounds = [0] + [int(round(b * FPS)) for _, _, b in segs[:-1]] + [total_frames]
    lines = []
    for k, (card, a, b) in enumerate(segs):
        nf = bounds[k + 1] - bounds[k]
        assert nf > 0, (card, nf)
        lines.append(f"file '{card}'")
        lines.append(f"duration {nf / FPS:.6f}")
    lines.append(f"file '{segs[-1][0]}'")
    txt = os.path.join(BASE, "slides_part2.txt")
    open(txt, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    out = os.path.join(BASE, "part2_base.mp4")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", txt,
                    "-vf", f"fps={FPS},format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "15",
                    "-r", str(FPS), "-frames:v", str(total_frames), out], check=True)
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                        "stream=nb_read_frames,r_frame_rate,width,height:format=duration", "-of", "default=nw=1", out],
                       capture_output=True, text=True, check=True)
    print(p.stdout.strip())
    print("boundaries:", bounds[:4], "...", bounds[-2:])


if __name__ == "__main__":
    main()
