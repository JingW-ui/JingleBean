#!/usr/bin/env python3
"""Render frames (v3) for the Jingle Bean podcast.

Changes vs v2:
  - brand "Jingle Bean" + new title / end cards ("Welcome to Jingle Bean." / "See you next time.")
  - bottom-right TTS credit watermark removed
  - main area: the English paragraph of the current part stays on screen in black;
    the word being spoken right now is pure YELLOW (#FF9000) and slightly enlarged (1.11x),
    then returns to normal. No grey text is used anywhere in the body or bottom subtitles.
  - one frame is produced for every word event (karaoke-style), named w0000.png ...
"""
import functools
import json
import os

from PIL import Image, ImageDraw, ImageFont
from brand import paste_tile

import brand as B
from zhutil import clean_zh


@functools.lru_cache(maxsize=None)
def _font(path, size, index=2):
    if path.endswith(".ttc"):
        return ImageFont.truetype(path, size, index=index)
    return ImageFont.truetype(path, size)

BASE = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(BASE, "frames3")
os.makedirs(FRAMES, exist_ok=True)

W, H = 1920, 1080
MX = 140
BLACK = (12, 12, 12)
DARK = (51, 51, 51)
GRAY = (120, 120, 120)
RULE = (226, 226, 226)
BAR_BG = (236, 236, 236)
GREEN = (16, 138, 92)
YELLOW = (255, 144, 0)       # karaoke highlight: pure yellow, no box / no dark backing
KARAOKE_SCALE = 1.11         # slight pop-up while the word is being spoken

SANS_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
SANS_MED = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
SANS_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
SERIF_BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
LIB_SERIF_IT = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"
LIB_SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
LIB_SERIF_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
LIB_SERIF_BI = "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf"

F_KICKER = ImageFont.truetype(SANS_BOLD, 28, index=2)
F_HEAD = ImageFont.truetype(SANS_BOLD, 25, index=2)
F_HEAD2 = ImageFont.truetype(SANS_MED, 25, index=2)
F_META = ImageFont.truetype(SANS_REG, 22, index=2)
F_PART = ImageFont.truetype(SANS_MED, 24, index=2)
F_TAGLINE = ImageFont.truetype(LIB_SERIF_IT, 48)
F_TAGLINE_ZH = ImageFont.truetype(SANS_MED, 30, index=2)
F_LEVEL = ImageFont.truetype(SANS_BOLD, 25, index=2)
F_EP_KICK = ImageFont.truetype(SANS_BOLD, 28, index=2)
F_EP_TITLE = ImageFont.truetype(LIB_SERIF, 62)
F_EP_ZH = ImageFont.truetype(SANS_MED, 36, index=2)
F_BYE = ImageFont.truetype(B.BRAND_FONT_BI, 138)
F_BYE_ZH = ImageFont.truetype(SANS_MED, 38, index=2)
F_BYE_META = ImageFont.truetype(LIB_SERIF_IT, 34)
F_BRAND_SM = ImageFont.truetype(SANS_BOLD, 24, index=2)

RAIL_Y = 996
RAIL_H = 4
RAIL_X0, RAIL_X1 = MX, W - MX

PARA_INK = (12, 12, 12)
PARA_DIM = PARA_INK              # all body text stays black except the spoken word
PARA_FUTURE = PARA_INK           # no gray: spoken word uses yellow + slight scale only
SUB_ZH_COLOR = PARA_INK
SUB_EN_COLOR = PARA_INK
SUB_RULE_Y = 816
SUB_ZH_CY = 862
SUB_EN_CY = 930
PARA_X0 = 250
PARA_MAXW = 1420
PARA_TOP = 172
PARA_BOTTOM = 796


# ----------------------------------------------------------------------------- helpers
def tracked_width(text, font, tracking):
    return sum(font.getlength(ch) for ch in text) + tracking * (len(text) - 1)


def draw_tracked(d, cx, y, text, font, tracking, fill, anchor_v="m"):
    total = tracked_width(text, font, tracking)
    x = cx - total / 2
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill, anchor="l" + anchor_v)
        x += font.getlength(ch) + tracking
    return total


def draw_tracked_left(d, x, y, text, font, tracking, fill):
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill, anchor="lm")
        x += font.getlength(ch) + tracking
    return x


def draw_bean(img, cx, cy, w, h, angle=B.BRAND_BEAN_ANGLE, color=GREEN):
    """Brand coffee-bean glyph (green bean with its white crease)."""
    return B.draw_bean(img, cx, cy, w, h, angle=angle, color=color)


def base_canvas():
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([RAIL_X0, RAIL_Y, RAIL_X1, RAIL_Y + RAIL_H - 1], fill=BAR_BG)
    return img, d


def header(img, d, para_no, total_paras):
    x = MX
    draw_bean(img, x + 10, 86, 21, 12)
    x += 32
    x = draw_tracked_left(d, x, 86, "JINGLE BEAN", F_HEAD, 5, BLACK)
    x += 10
    d.rectangle([x, 74, x + 2, 98], fill=(190, 190, 190))
    x += 22
    d.text((x, 86), "A Softer Start to the 2027 Reset", font=F_HEAD2, fill=(70, 70, 70), anchor="lm")
    d.text((W - MX, 86), f"{para_no:02d} / {total_paras:02d}", font=F_PART, fill=DARK, anchor="rm")
    d.text((W - MX - 96, 87), "PART", font=F_META, fill=GRAY, anchor="rm")


def draw_footer(img, d):
    draw_bean(img, MX + 9, 1041, 19, 11)
    d.text((MX + 30, 1042), "Jingle Bean  ·  EP.01", font=F_META, fill=GRAY, anchor="lm")
    # bottom-right intentionally left blank (no TTS watermark)


def draw_subtitles(d, cue):
    zh = cue["zh"]
    zsize = 50
    while zsize > 30:
        zf = _font(SANS_BOLD, zsize)
        if zf.getlength(zh) <= 1620:
            break
        zsize -= 2
    d.text((W / 2, SUB_ZH_CY), zh, font=zf, fill=SUB_ZH_COLOR, anchor="mm")
    en = cue["en"]
    esize = 31
    while esize > 20:
        ef = _font(LIB_SERIF_IT, esize)
        if ef.getlength(en) <= 1620:
            break
        esize -= 1
    d.text((W / 2, SUB_EN_CY), en, font=ef, fill=SUB_EN_COLOR, anchor="mm")


# ----------------------------------------------------------------------------- paragraph karaoke
class ParaLayout:
    """Stable wrapping for one paragraph + per-word timing (tokens are shared, never re-wrapped)."""

    def __init__(self, para, sentences):
        self.para = para
        self.tokens = []  # dict(text, local_sent, abs_sent, start, end)
        self.sent_local = {}   # abs sentence idx -> local index
        self.sent_tokens = {}  # abs sentence idx -> [token indices]
        for li, s in enumerate(sentences):
            self.sent_local[s["idx"]] = li
            ids = []
            for k, tok in enumerate(s["en"].split()):
                w = s["words"][k]
                ids.append(len(self.tokens))
                self.tokens.append({"text": tok, "li": li, "si": s["idx"],
                                    "start": w["start"], "end": w["end"]})
            self.sent_tokens[s["idx"]] = ids
        # Every token occupies its regular-width slot and the layout is computed ONCE per
        # paragraph, so nothing moves while words light up.  All non-current words stay black;
        # the word being spoken is drawn pure YELLOW and slightly enlarged (capped so it never
        # collides with neighbours), then returns to the normal size and black colour.
        for size in range(52, 27, -2):
            fr = _font(LIB_SERIF, size)
            space = fr.getlength(" ") + 7   # a little extra room so the popped-up word never collides
            lines, cur, cur_w = [], [], 0.0
            for ti, t in enumerate(self.tokens):
                w = fr.getlength(t["text"])
                if cur and cur_w + w > PARA_MAXW:
                    lines.append(cur)
                    cur, cur_w = [], 0.0
                if cur:
                    cur_w += space
                cur.append((ti, cur_w))
                cur_w += w
            if cur:
                lines.append(cur)
            lh = int(round(size * 1.56))
            if len(lines) * lh <= (PARA_BOTTOM - PARA_TOP - 16):
                break
        self.size, self.lines, self.lh = size, lines, lh
        self.gap = space
        self.f_reg = fr
        self.f_big = _font(LIB_SERIF, int(round(size * KARAOKE_SCALE)))
        block_h = len(lines) * lh
        self.top = PARA_TOP + (PARA_BOTTOM - PARA_TOP - block_h) / 2

    def draw(self, d, active_si, cur_ti):
        active_local = self.sent_local[active_si]
        for li, line in enumerate(self.lines):
            baseline = self.top + li * self.lh + self.lh * 0.74
            for ti, xoff in line:
                t = self.tokens[ti]
                if t["li"] != active_local:
                    font, fill = self.f_reg, PARA_DIM
                elif ti == cur_ti:
                    # pop-up: slightly larger font, horizontally centred on the normal slot, baseline
                    # kept; pure yellow fill with a thin same-colour stroke (no dark backing).
                    # The growth is capped per word so it never eats the gap to its neighbours.
                    w_reg = self.f_reg.getlength(t["text"])
                    cx = PARA_X0 + xoff + w_reg / 2
                    allowed = self.gap / 2 - 1.5     # max growth per side (~9 px clearance incl. 1 px stroke)
                    big_size = int(round(self.size * KARAOKE_SCALE))
                    while big_size > self.size:
                        fb = _font(LIB_SERIF, big_size)
                        if (fb.getlength(t["text"]) - w_reg) / 2 <= allowed:
                            break
                        big_size -= 1
                    fb = _font(LIB_SERIF, max(big_size, self.size))
                    d.text((cx, baseline), t["text"], font=fb, fill=YELLOW,
                           stroke_width=1, stroke_fill=YELLOW, anchor="ms")
                    continue
                elif ti < cur_ti:
                    font, fill = self.f_reg, PARA_INK
                else:
                    font, fill = self.f_reg, PARA_FUTURE
                d.text((PARA_X0 + xoff, baseline), t["text"], font=font, fill=fill, anchor="ls")


# ----------------------------------------------------------------------------- cards
# ---- intro card layout (shared with render_intro_anim.py; keep both in sync) ----
Y_KICK = 112          # WELCOME TO
Y_BRAND = 322         # baseline of the wordmark "Jingle Bean + bean"
BRAND_SIZE = 172      # wordmark font size (px)
Y_SLOGAN = 404        # Speak slowly. Keep speaking English.
Y_SLOGAN_ZH = 458     # 慢慢说，但坚持说英文。
Y_LEVEL = 518         # B2 – C1
Y_RULE = 580          # green rule
Y_EP = 612            # E P . 0 1
Y_TOPIC_KICK = 690    # TODAY'S TOPIC
Y_TITLE = 762         # A Softer Start to the 2027 Reset
Y_TITLE_ZH = 828      # 给 2027 的重启，一个更柔和的开始
TITLE_WORDS = "A Softer Start to the 2027 Reset".split()
TOPIC_KICK = "TODAY'S TOPIC"


def title_word_positions():
    """x position of each word of the episode title, centred as a whole line."""
    sp = F_EP_TITLE.getlength(" ")
    widths = [F_EP_TITLE.getlength(w) for w in TITLE_WORDS]
    total = sum(widths) + sp * (len(TITLE_WORDS) - 1)
    x = W / 2 - total / 2
    out = []
    for wd in widths:
        out.append(x)
        x += wd + sp
    return out


def render_title():
    """Static poster of the cold-open title card (same pixels as the settled intro animation frame)."""
    import intro_card
    cfg = json.load(open(os.path.join(BASE, "episode.json"), encoding="utf-8"))
    path = os.path.join(FRAMES, "card_title.png")
    intro_card.render_static(cfg, path)
    return path


def render_end():
    img, d = base_canvas()
    # small brand lockup
    txt = "JINGLE BEAN"
    tw = tracked_width(txt, F_BRAND_SM, 8)
    x0 = W / 2 - (tw + 36) / 2
    draw_bean(img, x0 + 10, 257, 23, 13)
    draw_tracked_left(d, x0 + 36, 258, txt, F_BRAND_SM, 8, (90, 90, 90))
    # See you next time.  (green full stop)
    line = "See you next time"
    pw = F_BYE.getlength(line)
    dot_gap, dot_r = 12, 13.5            # breathing room so the green full stop never touches "e"
    x0 = W / 2 - (pw + dot_gap + 2 * dot_r) / 2
    d.text((x0, 420), line, font=F_BYE, fill=BLACK, anchor="lm")
    dx, dy = x0 + pw + dot_gap + dot_r, 462
    paste_tile(img, B.bean_tile(37, 22), dx, dy, B.BRAND_BEAN_ANGLE)   # a little bean as the full stop
    d.rectangle([W / 2 - 36, 540, W / 2 + 36, 544], fill=GREEN)
    d.text((W / 2, 624), clean_zh("谢谢收听 · 我们下期再见"), font=F_BYE_ZH, fill=(60, 60, 60), anchor="mm")
    d.text((W / 2, 706), "EP.01  —  A Softer Start to the 2027 Reset", font=F_BYE_META, fill=(120, 120, 120), anchor="mm")
    draw_footer(img, d)
    path = os.path.join(FRAMES, "card_end.png")
    img.save(path, optimize=True)
    return path


# ----------------------------------------------------------------------------- main
def main():
    tl = json.load(open(os.path.join(BASE, "timeline2.json"), encoding="utf-8"))
    total_paras = max(p["para"] for p in tl["paragraphs"])
    layouts = {}
    for p in tl["paragraphs"]:
        sents = [s for s in tl["sentences"] if s["para"] == p["para"]]
        layouts[p["para"]] = ParaLayout(p, sents)

    render_title()
    render_end()

    cues = tl["cues"]
    end_card_start = tl["end_card_start"]
    events = [["card_title.png", 0.0, cues[0]["start"], None, None]]
    seq = 0
    for i, c in enumerate(cues):
        lay = layouts[c["para"]]
        t0 = c["start"]
        t1 = cues[i + 1]["start"] if i + 1 < len(cues) else end_card_start
        ids = lay.sent_tokens[c["sent"]]
        ws = [lay.tokens[ti] for ti in ids]
        times = [round(t0, 3)]
        for k in range(c["w0"], c["w1"] + 1):
            b = round(ws[k]["start"] - 0.06, 3)
            if t0 + 0.002 < b < t1 - 0.002:
                times.append(b)
        times = sorted(set(times))
        for j, ts in enumerate(times):
            te = times[j + 1] if j + 1 < len(times) else t1
            # current word at ts: last word whose (start - anticipation) <= ts; first word at cue start
            cur = 0
            for k, w in enumerate(ws):
                if w["start"] - 0.06 <= ts + 1e-6:
                    cur = k
            # token index inside the layout (tokens of a sentence are contiguous in order)
            cur_ti = ids[cur]
            # same highlight state as the previous event -> just prolong that frame
            if events[-1][3] == c["idx"] and events[-1][4] == cur_ti:
                events[-1][2] = te
                continue
            img, d = base_canvas()
            header(img, d, c["para"], total_paras)
            d.rectangle([MX, 134, W - MX, 135], fill=RULE)
            lay.draw(d, c["sent"], cur_ti)
            d.rectangle([MX, SUB_RULE_Y, W - MX, SUB_RULE_Y + 1], fill=(232, 232, 232))
            draw_subtitles(d, c)
            draw_footer(img, d)
            name = f"w{seq:04d}.png"
            img.save(os.path.join(FRAMES, name), compress_level=1)
            events.append([name, ts, te, c["idx"], cur_ti])
            seq += 1
    events.append(["card_end.png", end_card_start, tl["total"], None, None])
    # sanity: contiguous
    for k in range(len(events) - 1):
        assert abs(events[k][2] - events[k + 1][1]) < 1e-6, (events[k], events[k + 1])
    assert abs(events[0][1]) < 1e-6 and abs(events[-1][2] - tl["total"]) < 1e-6
    json.dump({"total": tl["total"], "events": events}, open(os.path.join(BASE, "events3.json"), "w"),
              ensure_ascii=False)
    print("rendered", len(events), "frames into", FRAMES)


if __name__ == "__main__":
    main()