#!/usr/bin/env python3
"""Jingle Bean cold-open title card + animated intro ("B" layout).

Concept: no spoken brand name. The brand lives in the visual header; the first seconds are spent on a
hook question and today's title, so the viewer hears *what the episode is about* immediately:

  0.35s  voice (hook):        "Do you really need a whole new you in 2027?"
                               -> italic hook line writes itself word by word while spoken
  ~3.7s  voice:               "Today's topic:"
                               -> green "— TODAY'S TOPIC —" label rises, green rule grows
  ~4.9s  voice (title):       "A Softer Start to the 2027 Reset"
                               -> the big title cascades in word by word, Chinese title follows
  top    brand lockup "● JINGLE BEAN" + tiny tagline "Speak slowly. Keep speaking English. · B2 – C1"
         (brand is shown, never spoken)
"""
import json
import math

from PIL import Image, ImageDraw, ImageFont, ImageChops

import brand as B
from zhutil import clean_zh

W, H = 1920, 1080
MX = 140
GREEN = B.GREEN
INK = (12, 12, 12)
RAIL_Y, RAIL_H, RAIL_X0, RAIL_X1 = 996, 4, MX, W - MX
BAR_BG = (236, 236, 236)

SANS_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
SANS_MED = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
SANS_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
SERIF_IT = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"

F_BRAND_SM = ImageFont.truetype(SANS_BOLD, 27, index=2)
F_TAG = ImageFont.truetype(SERIF_IT, 30)
F_HOOK = ImageFont.truetype(SERIF_IT, 72)
F_TOPIC = ImageFont.truetype(SANS_BOLD, 28, index=2)
F_ZH = ImageFont.truetype(SANS_MED, 42, index=2)
F_META = ImageFont.truetype(SANS_REG, 22, index=2)

Y_BRAND = 104
Y_TAG = 152
Y_HOOK = 340
Y_RULE = 428
Y_TOPIC = 488
Y_TITLE = 606
Y_ZH = 718
TITLE_SIZE = 108
TITLE_MAX_W = 1600
HOOK_RULE_HALF = 28          # short green rule under the hook question
RISE_HOOK = 10
RISE_TITLE = 24
DY_BRAND = 8
DY_TOPIC = 10
DY_ZH = 14


def tracked_width(text, font, tracking):
    return sum(font.getlength(ch) for ch in text) + tracking * (len(text) - 1)


def clean_cfg(cfg):
    """Defaults + shape used by the renderer (also imported by the template)."""
    c = dict(cfg)
    c.setdefault("brand", "Jingle Bean")
    c.setdefault("topic_label", "TODAY'S TOPIC")
    c.setdefault("tagline", f"{cfg.get('slogan_en', 'Speak slowly. Keep speaking English.')}  ·  {cfg.get('level', 'B2 – C1')}")
    return c


class Layout:
    def __init__(self, cfg):
        self.cfg = clean_cfg(cfg)
        self.hook = self.cfg["hook_en"].split()
        self.title = self.cfg["title_en"].split()
        # title font auto-fit
        size = TITLE_SIZE
        while size > 44 and self._line_w(self.title, ImageFont.truetype(SERIF, size)) > TITLE_MAX_W:
            size -= 2
        self.f_title = ImageFont.truetype(SERIF, size)
        self.title_x = self._positions(self.title, self.f_title)
        self.hook_x = self._positions(self.hook, F_HOOK)
        self.topic_w = tracked_width(self.cfg["topic_label"], F_TOPIC, 6)

    @staticmethod
    def _line_w(words, font):
        return sum(font.getlength(w) for w in words) + font.getlength(" ") * (len(words) - 1)

    def _positions(self, words, font):
        sp = font.getlength(" ")
        x = W / 2 - self._line_w(words, font) / 2
        out = []
        for w in words:
            out.append(x)
            x += font.getlength(w) + sp
        return out


# ----------------------------------------------------------------------------- timing from TTS alignment
def compute_timings(words, vo_at, lay):
    """All times in seconds from intro start; voice begins at vo_at. Alignment words =
    <hook words> + ["Today's", "topic:"] + <title words>."""
    nh, nt = len(lay.hook), len(lay.title)
    assert len(words) == nh + 2 + nt, (len(words), nh + 2 + nt)
    got = [w["word"] for w in words]
    assert [w.lower().strip(".,?:") for w in got[:nh]] == [w.lower().strip(".,?:") for w in lay.hook], got
    assert got[nh].lower().startswith("today") and got[nh + 1].lower().startswith("topic"), got[nh:nh + 2]
    assert [w.lower().strip(".,?:") for w in got[nh + 2:]] == [w.lower().strip(".,?:") for w in lay.title], got
    at = [vo_at + w["startTime"] for w in words]
    speech_end = vo_at + words[-1]["endTime"]
    tm = {
        "vo_at": vo_at, "speech_end": speech_end,
        "brand_t": 0.06, "brand_d": 0.40,
        "tag_t": 0.24, "tag_d": 0.40,
        "hook_ts": [t - 0.03 for t in at[:nh]], "hook_d": 0.26,
        "rule_t": vo_at + words[nh - 1]["endTime"] + 0.08, "rule_d": 0.30,
        "topic_t": at[nh] + 0.02, "topic_d": 0.36,
        "topic_rule_t": at[nh] + 0.28, "topic_rule_d": 0.32,
        "title_ts": [t - 0.04 for t in at[nh + 2:]], "title_d": 0.30,
        "zh_t": at[-1] + 0.20, "zh_d": 0.32,
    }
    tm["settle_t"] = max(tm["zh_t"] + tm["zh_d"], max(tm["title_ts"]) + tm["title_d"]) + 0.04
    return tm


# ----------------------------------------------------------------------------- drawing
def _clamp(u):
    return 0.0 if u < 0 else 1.0 if u > 1 else u


def _ease(u):
    u = _clamp(u)
    return 1 - (1 - u) ** 3


def _txt(d, xy, s, font, rgb, a, anchor):
    if a <= 0.003:
        return
    d.text(xy, s, font=font, fill=tuple(rgb) + (int(round(255 * _clamp(a))),), anchor=anchor)


def _base(w, h):
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([RAIL_X0, RAIL_Y, RAIL_X1, RAIL_Y + RAIL_H - 1], fill=BAR_BG)
    return img, d


def _footer(img, d, ep):
    B.draw_bean(img, MX + 9, 1041, 19, 11)
    d.text((MX + 30, 1042), f"Jingle Bean  ·  EP.{ep}", font=F_META, fill=(120, 120, 120), anchor="lm")


def render_frame(cfg, lay, tm, t):
    cfg = lay.cfg
    ep = str(cfg.get("ep_no", "01"))
    img, d = _base(W, H)
    _footer(img, d, ep)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    o = ImageDraw.Draw(ov)

    # brand lockup (top, centred) : ● JINGLE BEAN with flanking rules
    txt_tracked = cfg["brand"].upper()
    tw = tracked_width(txt_tracked, F_BRAND_SM, 10)
    bw, bh, gap = 27, 15, 14
    total = bw + gap + tw
    x0 = W / 2 - total / 2
    u = _clamp((t - tm["brand_t"]) / tm["brand_d"])
    if u > 0:
        e = _ease(u)
        y = Y_BRAND + DY_BRAND * (1 - e)
        x = x0 + bw + gap
        for ch in txt_tracked:
            _txt(o, (x, y), ch, F_BRAND_SM, (40, 40, 40), e, "lm")
            x += F_BRAND_SM.getlength(ch) + 10
        if e > 0.003:
            o.rectangle([x0 - 150, y, x0 - 40, y + 1], fill=(190, 190, 190, int(255 * e)))
            o.rectangle([x0 + total + 40, y, x0 + total + 150, y + 1], fill=(190, 190, 190, int(255 * e)))

    # tiny tagline (brand slogan, visual only)
    u = _clamp((t - tm["tag_t"]) / tm["tag_d"])
    if u > 0:
        e = _ease(u)
        _txt(o, (W / 2, Y_TAG + 6 * (1 - e)), cfg["tagline"], F_TAG, (132, 132, 132), e, "mm")

    # hook question, word by word, "2027?" in brand green
    for k, (w, x) in enumerate(zip(lay.hook, lay.hook_x)):
        u = _clamp((t - tm["hook_ts"][k]) / tm["hook_d"])
        if u > 0:
            e = _ease(u)
            col = GREEN if w.strip(".,?:!").isdigit() else (34, 34, 34)
            _txt(o, (x, Y_HOOK + RISE_HOOK * (1 - e)), w, F_HOOK, col, e, "lm")

    # short green rule under the hook
    u = _clamp((t - tm["rule_t"]) / tm["rule_d"])
    if u > 0:
        e = _ease(u)
        half = HOOK_RULE_HALF * e
        o.rectangle([W / 2 - half, Y_RULE, W / 2 + half, Y_RULE + 2], fill=GREEN + (int(255 * _clamp(u * 2)),))

    # TODAY'S TOPIC label + rules growing outwards
    u = _clamp((t - tm["topic_t"]) / tm["topic_d"])
    if u > 0:
        e = _ease(u)
        y = Y_TOPIC + DY_TOPIC * (1 - e)
        x = W / 2 - lay.topic_w / 2
        for ch in cfg["topic_label"]:
            _txt(o, (x, y), ch, F_TOPIC, (40, 40, 40), e, "lm")
            x += F_TOPIC.getlength(ch) + 6
    u = _clamp((t - tm["topic_rule_t"]) / tm["topic_rule_d"])
    if u > 0:
        e = _ease(u)
        y = Y_TOPIC
        inner = lay.topic_w / 2 + 26
        ext = 76 * e
        o.rectangle([W / 2 - inner - ext, y, W / 2 - inner, y + 1], fill=GREEN + (int(255 * e),))
        o.rectangle([W / 2 + inner, y, W / 2 + inner + ext, y + 1], fill=GREEN + (int(255 * e),))

    # big title, word cascade
    for k, (w, x) in enumerate(zip(lay.title, lay.title_x)):
        u = _clamp((t - tm["title_ts"][k]) / tm["title_d"])
        if u > 0:
            e = _ease(u)
            _txt(o, (x, Y_TITLE + RISE_TITLE * (1 - e)), w, lay.f_title, INK, e, "lm")

    # Chinese title (punctuation removed by rule)
    u = _clamp((t - tm["zh_t"]) / tm["zh_d"])
    if u > 0:
        e = _ease(u)
        _txt(o, (W / 2, Y_ZH + DY_ZH * (1 - e)), clean_zh(cfg["title_zh"]), F_ZH, (64, 64, 64), e, "mm")

    out = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")

    # the brand bean (pasted after compositing so the settled frame is pixel-identical to the static card)
    if u_ok(t, tm):
        e = _ease(_clamp((t - tm["brand_t"]) / tm["brand_d"]))
        y = Y_BRAND + DY_BRAND * (1 - e)
        B.paste_tile(out, B.bean_tile(bw, bh), x0 + bw / 2, y, B.BRAND_BEAN_ANGLE)
    return out


def u_ok(t, tm):
    return t - tm["brand_t"] > 0


def render_static(cfg, out_path):
    lay = Layout(cfg)
    tm = {"brand_t": -9, "brand_d": 1, "tag_t": -9, "tag_d": 1, "hook_ts": [-9] * len(lay.hook), "hook_d": 1,
          "rule_t": -9, "rule_d": 1, "topic_t": -9, "topic_d": 1, "topic_rule_t": -9, "topic_rule_d": 1,
          "title_ts": [-9] * len(lay.title), "title_d": 1, "zh_t": -9, "zh_d": 1}
    render_frame(cfg, lay, tm, 0.0).save(out_path, optimize=True)
    return out_path