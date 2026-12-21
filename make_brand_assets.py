#!/usr/bin/env python3
"""Jingle Bean podcast — reusable brand-asset generator (cold-open intro + outro card + clips).

Edit episode.json, drop the audio into ./audio_brand, then run:  python3 make_brand_assets.py

Inputs  (./audio_brand):  welcome.mp3 + welcome.meta.json   (TTS 3.0 团子, word alignment)
                          outro.mp3   + outro.meta.json
                          theme_intro.m4a  (a ~5–6 s jingle; it enters under the hook at intro_music_at)
                          theme_outro.m4a  (length >= outro_dur)
Outputs (./build):        card_title.png  card_end.png  frames_intro_anim/fNNN.png
                          intro.wav  outro.wav  intro.mp4  outro.mp4  brand_timing.json

Cold-open intro (brand is shown in the header, never spoken):
  welcome.mp3 = "<hook question>? Today's topic: <title>."
  hook words   -> italic hook line is written word by word while spoken
  "Today's"    -> green TODAY'S TOPIC label + rules
  title words  -> big title cascades word by word, Chinese title follows
All times are derived from the word alignment in welcome.meta.json (see intro_card.compute_timings).
"""
import json
import os
import shutil
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import brand as B                                   # noqa: E402
import intro_card as IC                             # noqa: E402
from zhutil import clean_zh                          # noqa: E402

W, H = 1920, 1080
MX = 140
INK = (12, 12, 12)
GRAY = (120, 120, 120)
GREEN = B.GREEN
RAIL_Y, RAIL_H, RAIL_X0, RAIL_X1 = 996, 4, MX, W - MX
BAR_BG = (236, 236, 236)

SANS_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
SANS_MED = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
SANS_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
LIB_SERIF_IT = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"

F_BYE = ImageFont.truetype(B.BRAND_FONT_BI, 138)
F_BYE_ZH = ImageFont.truetype(SANS_MED, 38, index=2)
F_BYE_META = ImageFont.truetype(LIB_SERIF_IT, 34)
F_BRAND_SM = ImageFont.truetype(SANS_BOLD, 24, index=2)
F_META = ImageFont.truetype(SANS_REG, 22, index=2)


def tracked_width(text, font, tracking):
    return sum(font.getlength(ch) for ch in text) + tracking * (len(text) - 1)


def draw_tracked_left(d, x, y, text, font, tracking, fill):
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill, anchor="lm")
        x += font.getlength(ch) + tracking
    return x


def base_canvas():
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([RAIL_X0, RAIL_Y, RAIL_X1, RAIL_Y + RAIL_H - 1], fill=BAR_BG)
    return img, d


def footer(img, d, ep):
    B.draw_bean(img, MX + 9, 1041, 19, 11)
    d.text((MX + 30, 1042), f"Jingle Bean  ·  EP.{ep}", font=F_META, fill=GRAY, anchor="lm")


def render_end_card(cfg, path):
    img, d = base_canvas()
    ep = str(cfg.get("ep_no", "01"))
    txt_l = cfg.get("brand", "Jingle Bean").upper()
    tw = tracked_width(txt_l, F_BRAND_SM, 8)
    x0 = W / 2 - (tw + 36) / 2
    B.draw_bean(img, x0 + 10, 257, 23, 13)
    draw_tracked_left(d, x0 + 36, 258, txt_l, F_BRAND_SM, 8, (90, 90, 90))
    line = cfg.get("bye_en", "See you next time")
    pw = F_BYE.getlength(line)
    dot_gap, dot_r = 12, 13.5
    x0 = W / 2 - (pw + dot_gap + 2 * dot_r) / 2
    d.text((x0, 420), line, font=F_BYE, fill=INK, anchor="lm")
    dx, dy = x0 + pw + dot_gap + dot_r, 462
    B.paste_tile(img, B.bean_tile(37, 22), dx, dy, B.BRAND_BEAN_ANGLE)
    d.rectangle([W / 2 - 36, 540, W / 2 + 36, 544], fill=GREEN)
    d.text((W / 2, 624), clean_zh(cfg.get("bye_zh", "谢谢收听 · 我们下期再见")), font=F_BYE_ZH, fill=(60, 60, 60), anchor="mm")
    d.text((W / 2, 706), f"EP.{ep}  —  {cfg['title_en']}", font=F_BYE_META, fill=(120, 120, 120), anchor="mm")
    footer(img, d, ep)
    img.save(path, optimize=True)


# ----------------------------------------------------------------------------- audio mix
SR = 48000


def decode(path, channels):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", str(channels), "-ar", str(SR), "-"],
                         stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64).reshape(-1, channels)


def fit(a, n):
    return a[:n].copy() if len(a) >= n else np.vstack([a, np.zeros((n - len(a), a.shape[1]))])


def fade(a, fin=0.03, fout=0.25):
    w = a.copy()
    ni, no = int(fin * SR), int(fout * SR)
    if ni:
        w[:ni] *= (np.linspace(0, 1, ni) ** 2)[:, None]
    if no:
        w[-no:] *= (np.cos(np.linspace(0, np.pi / 2, no)) ** 2)[:, None]
    return w


def duck_env(n, t0, t1, depth_db, ramp_dn=0.10, ramp_up=0.20):
    g = np.ones(n)
    d = 10 ** (depth_db / 20)
    i0, i1 = int(t0 * SR), int(t1 * SR)
    a, b = int(ramp_dn * SR), int(ramp_up * SR)
    s, e = max(0, i0 - a), min(n, i1 + b)
    seg = np.ones(e - s)
    x0, x1 = max(s, i0 - a), min(e, i0)
    if x1 > x0:
        k = np.linspace(0, 1, x1 - x0); seg[x0 - s:x1 - s] = 1 - (1 - d) * (0.5 - 0.5 * np.cos(np.pi * k))
    x0, x1 = max(s, i0), min(e, i1)
    if x1 > x0:
        seg[x0 - s:x1 - s] = d
    x0, x1 = max(s, i1), min(e, i1 + b)
    if x1 > x0:
        k = np.linspace(0, 1, x1 - x0); seg[x0 - s:x1 - s] = d + (1 - d) * (0.5 - 0.5 * np.cos(np.pi * k))
    g[s:e] = seg
    return g


def mix_voice(music_file, dur, mp3, meta_file, vo_at, duck_db, wav_out, music_at=0.0, music_fout=0.25):
    meta = json.load(open(meta_file, encoding="utf-8"))
    sp_end = meta["words"][-1]["endTime"]
    v = decode(mp3, 1)[: int(round((sp_end + 0.15) * SR))]
    n = int(round(dur * SR))
    m0 = int(round(music_at * SR))
    assert m0 < n
    m = fade(fit(decode(music_file, 2), n - m0), 0.04 if music_at > 0 else 0.02, music_fout)
    mix = np.zeros((n, 2))
    mix[m0:] = m * duck_env(n, vo_at - 0.02, vo_at + sp_end + 0.02, duck_db)[m0:, None]
    i0 = int(round(vo_at * SR))
    assert i0 + len(v) <= n, f"voice line ({vo_at}+{sp_end:.2f}s) exceeds clip length {dur}s"
    mix[i0:i0 + len(v)] += v
    peak = float(np.max(np.abs(mix)))
    if peak > 0.98:
        mix *= 0.98 / peak
    with wave.open(wav_out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())
    return sp_end


def mux(frame_png, wav, dur, out, fade_in=None, fade_out=None):
    vf = "fps=30,format=yuv420p"
    if fade_in:
        vf += f",fade=t=in:st=0:d={fade_in}:color=white"
    if fade_out:
        vf += f",fade=t=out:st={round(dur - fade_out, 3)}:d={fade_out}:color=white"
    af = f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,afade=t=out:st={round(dur - 0.15, 3)}:d=0.15"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-loop", "1", "-framerate", "30", "-t", f"{dur}", "-i", frame_png, "-i", wav,
                    "-filter_complex", f"[0:v]{vf}[v];[1:a]{af}[a]", "-map", "[v]", "-map", "[a]",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart",
                    "-shortest", out], check=True)


def main():
    cfg = json.load(open(os.path.join(HERE, "episode.json"), encoding="utf-8"))
    audio_dir = os.path.join(HERE, "audio_brand")
    out_dir = os.path.join(HERE, "build")
    anim_dir = os.path.join(out_dir, "frames_intro_anim")
    os.makedirs(out_dir, exist_ok=True)

    # ---- timing from the TTS word alignment ----
    wmeta = json.load(open(os.path.join(audio_dir, "welcome.meta.json"), encoding="utf-8"))
    lay = IC.Layout(cfg)
    vo_at = float(cfg.get("welcome_at", 0.35))
    tm = IC.compute_timings(wmeta["words"], vo_at, lay)
    speech_end = tm["speech_end"]
    intro_dur = float(cfg["intro_dur"])
    assert speech_end + 0.05 <= intro_dur, f"intro_dur={intro_dur}s too short for voice ending at {speech_end:.2f}s"
    assert tm["settle_t"] <= intro_dur + 1e-6, f"intro_dur={intro_dur}s too short: last animation ends at {tm['settle_t']:.2f}s"

    # ---- cards: poster (= settled frame) + end card ----
    cover = os.path.join(out_dir, "card_title.png")
    endcard = os.path.join(out_dir, "card_end.png")
    IC.render_static(cfg, cover)
    render_end_card(cfg, endcard)

    # ---- intro animation frames ----
    if os.path.isdir(anim_dir):
        shutil.rmtree(anim_dir)
    os.makedirs(anim_dir)
    fps = 30
    n = int(round(intro_dur * fps))
    for f in range(n):
        IC.render_frame(cfg, lay, tm, f / fps).save(os.path.join(anim_dir, f"f{f:03d}.png"), optimize=True)
    k = min(n - 1, int(np.ceil(tm["settle_t"] * fps)))
    diff = np.abs(np.asarray(Image.open(os.path.join(anim_dir, f"f{k:03d}.png")).convert("RGB")).astype(int) -
                  np.asarray(Image.open(cover).convert("RGB")).astype(int))

    # ---- audio: intro (hook dry -> theme enters at intro_music_at under VO) + outro ----
    music_at = float(cfg.get("intro_music_at", 0.0))
    intro_wav, outro_wav = os.path.join(out_dir, "intro.wav"), os.path.join(out_dir, "outro.wav")
    mix_voice(os.path.join(audio_dir, "theme_intro.m4a"), intro_dur, os.path.join(audio_dir, "welcome.mp3"),
              os.path.join(audio_dir, "welcome.meta.json"), vo_at, cfg.get("duck_intro_db", -8.5), intro_wav,
              music_at=music_at, music_fout=0.20)
    ometa = json.load(open(os.path.join(audio_dir, "outro.meta.json"), encoding="utf-8"))
    mix_voice(os.path.join(audio_dir, "theme_outro.m4a"), float(cfg["outro_dur"]), os.path.join(audio_dir, "outro.mp3"),
              os.path.join(audio_dir, "outro.meta.json"), float(cfg.get("outro_at", 0.45)),
              cfg.get("duck_outro_db", -7.5), outro_wav)

    intro_mp4, outro_mp4 = os.path.join(out_dir, "intro.mp4"), os.path.join(out_dir, "outro.mp4")
    mux(cover, intro_wav, intro_dur, intro_mp4, fade_in=0.30, fade_out=0.20)
    mux(endcard, outro_wav, float(cfg["outro_dur"]), outro_mp4, fade_out=0.8)

    timing = {"episode": str(cfg.get("ep_no", "01")), "intro_dur": intro_dur, "outro_dur": float(cfg["outro_dur"]),
              "welcome_at": vo_at, "welcome_speech_end": round(speech_end, 3),
              "intro_music_at": music_at,
              "outro_at": float(cfg.get("outro_at", 0.45)),
              "outro_speech_end": round(float(cfg.get("outro_at", 0.45)) + ometa["words"][-1]["endTime"], 3),
              "intro_frames": n, "settled_frame": f"f{k:03d}.png",
              "settled_vs_card_max_diff": int(diff.max()),
              "timings": {kk: (round(v, 3) if isinstance(v, float) else [round(x, 3) for x in v]) for kk, v in tm.items()}}
    json.dump(timing, open(os.path.join(out_dir, "brand_timing.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({kk: timing[kk] for kk in ("episode", "intro_dur", "outro_dur", "welcome_speech_end",
                                                 "outro_speech_end", "intro_frames", "settled_frame",
                                                 "settled_vs_card_max_diff")}, ensure_ascii=False))
    print("done ->", out_dir)


if __name__ == "__main__":
    main()