#!/usr/bin/env python3
"""Render the 4.2 s Part-2 chapter card ("PART 2 / 逐句精讲") for Jingle Bean.

White paper, small brand lockup at the top, a green bean drops into the centre, a pure-yellow
ripple lands with it, then "PART 2" + "逐句精讲" rise in time with the VO
"Part two. Let's take it sentence by sentence."
"""
import json, math, os, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import brand as B

BASE = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(BASE, "frames_transition")
OUT = os.path.join(BASE, "转场与精讲样板")
FPS = 30
DUR = 4.2

W, H = 1920, 1080
MX = 140
GREEN = B.GREEN
INK = (12, 12, 12)
YELLOW = (255, 144, 0)
GRAY = (132, 132, 132)
RULE_GRAY = (226, 226, 226)
BAR_BG = (236, 236, 236)
RAIL_Y, RAIL_H = 996, 4

SANS_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
SANS_MED = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
SANS_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
SERIF_BOLD_CJK = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
LIB_SERIF_IT = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"

F_BRAND_SM = ImageFont.truetype(SANS_BOLD, 27, index=2)
F_TAG = ImageFont.truetype(LIB_SERIF_IT, 30)
F_TOPIC = ImageFont.truetype(SANS_BOLD, 31, index=2)
F_TITLE = ImageFont.truetype(SERIF_BOLD_CJK, 148, index=2)
F_SUB_EN = ImageFont.truetype(LIB_SERIF_IT, 37)
F_SUB_ZH = ImageFont.truetype(SANS_MED, 30, index=2)
F_META = ImageFont.truetype(SANS_REG, 22, index=2)

Y_BRAND = 104
Y_TAG = 152
Y_BEAN = 356
Y_TOPIC = 450
Y_TITLE = 576
Y_SUB = 712

BEAN_CX = W / 2
BEAN_W, BEAN_H = 58, 34
TOPIC_TEXT = "PART 2"
TITLE_TEXT = "逐句精讲"
SUB_EN = "Sentence by sentence"
SUB_ZH = "  ·  10 个长难句"
TRACK_TITLE = 18


def clamp(u):
    return 0.0 if u < 0 else 1.0 if u > 1 else u


def ease(u):
    u = clamp(u)
    return 1 - (1 - u) ** 3


def tracked_width(text, font, tracking):
    return sum(font.getlength(ch) for ch in text) + tracking * (len(text) - 1)


def txt(d, xy, s, font, rgb, a, anchor):
    if a <= 0.003:
        return
    d.text(xy, s, font=font, fill=tuple(rgb) + (int(round(255 * clamp(a))),), anchor=anchor)


def base_canvas(ep="01"):
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([MX, RAIL_Y, W - MX, RAIL_Y + RAIL_H - 1], fill=BAR_BG)
    B.draw_bean(img, MX + 9, 1042, 19, 11)
    d.text((MX + 30, 1042), f"Jingle Bean  ·  EP.{ep}", font=F_META, fill=(120, 120, 120), anchor="lm")
    return img, d


def subline_width():
    return F_SUB_EN.getlength(SUB_EN) + F_SUB_ZH.getlength(SUB_ZH)


def draw_header(d, o, t, tagline):
    # brand lockup, centred, exactly like the cold-open card
    txt_tracked = "JINGLE BEAN"
    tw = tracked_width(txt_tracked, F_BRAND_SM, 10)
    bw, bh, gap = 27, 15, 14
    total = bw + gap + tw
    x0 = W / 2 - total / 2
    u = clamp((t - 0.02) / 0.36)
    if u > 0:
        e = ease(u)
        y = Y_BRAND + 8 * (1 - e)
        x = x0 + bw + gap
        for ch in txt_tracked:
            txt(o, (x, y), ch, F_BRAND_SM, (40, 40, 40), e, "lm")
            x += F_BRAND_SM.getlength(ch) + 10
        if e > 0.003:
            o.rectangle([x0 - 150, y, x0 - 40, y + 1], fill=(190, 190, 190, int(255 * e)))
            o.rectangle([x0 + total + 40, y, x0 + total + 150, y + 1], fill=(190, 190, 190, int(255 * e)))
    u = clamp((t - 0.16) / 0.38)
    if u > 0:
        e = ease(u)
        txt(o, (W / 2, Y_TAG + 6 * (1 - e)), tagline, F_TAG, GRAY, e, "mm")
    return x0 + bw / 2, Y_BRAND + 8 * (1 - ease(clamp((t - 0.02) / 0.36))), u


def draw_title(o, t):
    tw = tracked_width(TITLE_TEXT, F_TITLE, TRACK_TITLE)
    x = W / 2 - tw / 2
    for k, ch in enumerate(TITLE_TEXT):
        u = clamp((t - (0.90 + 0.075 * k)) / 0.34)
        if u > 0:
            e = ease(u)
            y = Y_TITLE + 26 * (1 - e)
            txt(o, (x, y), ch, F_TITLE, INK, e, "lm")
        x += F_TITLE.getlength(ch) + TRACK_TITLE


def draw_topic(o, t):
    tw = tracked_width(TOPIC_TEXT, F_TOPIC, 10)
    u = clamp((t - 0.54) / 0.36)
    if u > 0:
        e = ease(u)
        y = Y_TOPIC + 10 * (1 - e)
        x = W / 2 - tw / 2
        for ch in TOPIC_TEXT:
            txt(o, (x, y), ch, F_TOPIC, GREEN, e, "lm")
            x += F_TOPIC.getlength(ch) + 10
    u2 = clamp((t - 0.62) / 0.38)
    if u2 > 0:
        e = ease(u2)
        inner = tw / 2 + 26
        ext = 92 * e
        a = int(255 * e)
        o.rectangle([W / 2 - inner - ext, Y_TOPIC, W / 2 - inner, Y_TOPIC + 1], fill=GREEN + (a,))
        o.rectangle([W / 2 + inner, Y_TOPIC, W / 2 + inner + ext, Y_TOPIC + 1], fill=GREEN + (a,))


def draw_subline(o, t):
    u = clamp((t - 1.52) / 0.40)
    if u <= 0:
        return
    e = ease(u)
    tot = subline_width()
    x = W / 2 - tot / 2
    y = Y_SUB + 12 * (1 - e)
    txt(o, (x, y), SUB_EN, F_SUB_EN, (118, 118, 118), e, "lm")
    x += F_SUB_EN.getlength(SUB_EN)
    txt(o, (x, y - 1), SUB_ZH, F_SUB_ZH, (132, 132, 132), e, "lm")


def bean_state(t):
    """Return (cx, cy, w, h, angle, alpha) for the dropping bean."""
    t0, t1 = 0.14, 0.66
    u = clamp((t - t0) / (t1 - t0))
    e = 1 - (1 - u) ** 2.2                      # gentle ease-out fall
    y = 150 + (Y_BEAN - 150) * e
    angle = -86 + 56 * e
    w, h = 78, 45
    if t >= t1:
        tau = t - t1
        # small soft bounce, then settle
        y = Y_BEAN - 9 * math.exp(-7 * tau) * abs(math.sin(math.pi * tau / 0.16))
        angle = B.BRAND_BEAN_ANGLE + 6 * math.exp(-6 * tau) * math.sin(2 * math.pi * tau / 0.22)
        # quick squash-and-settle from 78x45 to 58x34
        s = 1 - 0.18 * math.exp(-14 * tau) * math.cos(2 * math.pi * tau / 0.12)
        k = ease(clamp(tau / 0.20))
        w = 58 + (78 - 58) * (1 - k)
        h = 34 + (45 - 34) * (1 - k)
        w *= s; h *= s
    if t < t0:
        return None
    return BEAN_CX, y, w, h, angle, 1.0


def render_frame(t, cfg, static=False):
    if static:
        t = 99.0
    ep = str(cfg.get("ep_no", "01"))
    img, d = base_canvas(ep)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    o = ImageDraw.Draw(ov)

    bx, by, tag_a = draw_header(d, o, (99.0 if static else t), cfg["tagline"])

    # yellow ripple when the bean lands
    if not static:
        tau = t - 0.66
        if 0 <= tau <= 0.60:
            u = tau / 0.60
            r = 42 + 58 * ease(u)
            a = (1 - u) ** 2 * 0.95
            o.ellipse([BEAN_CX - r * 1.45, Y_BEAN - r * 0.66, BEAN_CX + r * 1.45, Y_BEAN + r * 0.66],
                      outline=YELLOW + (int(255 * a),), width=3)

    draw_topic(o, (99.0 if static else t))
    draw_title(o, (99.0 if static else t))
    draw_subline(o, (99.0 if static else t))

    out = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    # header bean after compositing (stays crisp)
    B.paste_tile(out, B.bean_tile(27, 15), bx, by, B.BRAND_BEAN_ANGLE, alpha=tag_a if not static else 1.0)

    st = bean_state((99.0 if static else t))
    if st is not None:
        cx, cy, w, h, ang, alpha = st
        B.paste_tile(out, B.bean_tile(w, h), cx, cy, ang, alpha=alpha)
    return out


def main():
    cfg = json.load(open(os.path.join(BASE, "episode.json"), encoding="utf-8"))
    if os.path.isdir(FRAMES):
        shutil.rmtree(FRAMES)
    os.makedirs(FRAMES)
    os.makedirs(OUT, exist_ok=True)
    n = int(round(DUR * FPS))
    for f in range(n):
        render_frame(f / FPS, cfg).save(os.path.join(FRAMES, f"f{f:03d}.png"), optimize=True)
    # a static still for quick preview
    render_frame(0.0, cfg, static=True).save(os.path.join(OUT, "转场卡静帧-PART2.png"), optimize=True)
    print("rendered", n, "frames ->", FRAMES)


if __name__ == "__main__":
    main()
