#!/usr/bin/env python3
"""Assemble the 10-minute v2 episode:
  [Part 1] original cold-open intro + karaoke read-aloud (frames 0..6534 of base4)
  [Bridge] 4.2 s PART 2 chapter card (music A, chosen by user)
  [Part 2] 10 long-sentence cards + 5-pattern recap card (part2_base.mp4, 365.2 s)
  [Outro ] original 5 s end card (frames 6535..6684 of base4)
with a fresh full-length progress bar and -16 LUFS sound.
"""
import json, os, subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
FPS = 30
P1_FRAMES = 6535
TRANS_FRAMES = 126
P2_FRAMES = 10956
END_FRAMES = 150
TOTAL_FRAMES = P1_FRAMES + TRANS_FRAMES + P2_FRAMES + END_FRAMES
TOTAL = TOTAL_FRAMES / FPS
OUT = os.path.join(ROOT, "2027温柔重启-podcast-10分钟精讲版.mp4")


def run(cmd):
    print(">>", " ".join(cmd)[:500], flush=True)
    subprocess.run(cmd, check=True, cwd=BASE)


def main():
    fc = (
        f"[0:v]trim=end_frame={P1_FRAMES},setpts=PTS-STARTPTS[v0];"
        f"[1:v]setpts=PTS-STARTPTS,fps={FPS}[v1];"
        f"[2:v]setpts=PTS-STARTPTS,fps={FPS}[v2];"
        f"[3:v]trim=start_frame={P1_FRAMES}:end_frame={P1_FRAMES + END_FRAMES},setpts=PTS-STARTPTS[v3];"
        f"[v0][v1][v2][v3]concat=n=4:v=1:a=0,fps={FPS},format=yuv420p[cat];"
        f"[cat][4:v]overlay=x=140:y=996:format=auto:eof_action=pass,"
        f"fade=t=in:st=0:d=0.30:color=white,"
        f"fade=t=out:st={TOTAL - 0.8:.3f}:d=0.8:color=white[v];"
        f"[5:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]"
    )
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning", "-stats",
         "-i", "base4.mp4",
         "-i", "transition_base.mp4",
         "-i", "part2_base.mp4",
         "-i", "base4.mp4",
         "-framerate", "10", "-i", "frames_bar_full/b%05d.png",
         "-i", "master_full.wav",
         "-filter_complex", fc,
         "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-frames:v", str(TOTAL_FRAMES),
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", "-t", f"{TOTAL:.6f}", OUT])
    print("final:", OUT)


if __name__ == "__main__":
    main()
