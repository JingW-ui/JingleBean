#!/usr/bin/env python3
"""Render the 10 Part-2 long-sentence cards + the 5-pattern summary card (1920x1080)."""
import json, os, re
from PIL import Image, ImageDraw, ImageFont

import brand as B
from zhutil import clean_zh

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "part2_cards")
W, H = 1920, 1080
MX = 140
GREEN = B.GREEN
INK = (12, 12, 12)
DARK = (51, 51, 51)
GRAY = (120, 120, 120)
MID = (86, 86, 86)
RULE = (226, 226, 226)
BAR_BG = (236, 236, 236)
YELLOW = (255, 144, 0)
RAIL_Y, RAIL_H = 996, 4

SANS_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
SANS_MED = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
SANS_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
SERIF_BOLD_CJK = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
LIB_SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
LIB_SERIF_B = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
LIB_SERIF_BI = "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf"
C059_BI = B.BRAND_FONT_BI

F_HEAD = ImageFont.truetype(SANS_BOLD, 25, index=2)
F_HEAD2 = ImageFont.truetype(SANS_MED, 25, index=2)
F_META = ImageFont.truetype(SANS_REG, 22, index=2)
F_PART = ImageFont.truetype(SANS_MED, 24, index=2)
F_LABEL = ImageFont.truetype(SANS_BOLD, 24, index=2)
F_MARK = ImageFont.truetype(SANS_BOLD, 23, index=2)
F_ZH = ImageFont.truetype(SANS_MED, 30, index=2)
F_FORMULA_ZH = ImageFont.truetype(SANS_BOLD, 34, index=2)
F_PHRASE_ZH = ImageFont.truetype(SANS_MED, 24, index=2)
F_GIST_LABEL = ImageFont.truetype(SANS_BOLD, 26, index=2)
F_SERRAT = ImageFont.truetype(SERIF_BOLD_CJK, 106, index=2)
F_SUB_IT = ImageFont.truetype(LIB_SERIF_BI, 36)
F_SUM_EN = ImageFont.truetype(LIB_SERIF_B, 42)
F_SUM_ZH = ImageFont.truetype(SANS_MED, 26, index=2)
F_SUM_NO = ImageFont.truetype(SANS_BOLD, 28, index=2)

_is_cjk = lambda ch: bool(re.match(r"[\u3400-\u9fff]", ch))


def tracked_width(text, font, tracking):
    return sum(font.getlength(ch) for ch in text) + tracking * (len(text) - 1)


def draw_tracked_left(d, x, y, text, font, tracking, fill):
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill, anchor="lm")
        x += font.getlength(ch) + tracking
    return x


def wrap_cjk(text, font, max_w):
    words = text.split(" ")
    lines, cur = [], ""
    for w in words:
        trial = w if not cur else cur + " " + w
        if font.getlength(trial) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def base_canvas():
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([MX, RAIL_Y, W - MX, RAIL_Y + RAIL_H - 1], fill=BAR_BG)
    B.draw_bean(img, MX + 9, 1042, 19, 11)
    d.text((MX + 30, 1042), "Jingle Bean  ·  EP.01", font=F_META, fill=GRAY, anchor="lm")
    return img, d


def header(d, right_label="SENTENCE", right_val="01 / 10"):
    x = MX + 32
    x = draw_tracked_left(d, x, 86, "JINGLE BEAN", F_HEAD, 5, INK)
    x += 10
    d.rectangle([x, 74, x + 2, 98], fill=(190, 190, 190))
    x += 22
    d.text((x, 86), "PART 2  ·  逐句精讲", font=F_HEAD2, fill=(70, 70, 70), anchor="lm")
    if right_val:
        d.text((W - MX, 86), right_val, font=F_PART, fill=DARK, anchor="rm")
        d.text((W - MX - 102, 87), right_label, font=F_META, fill=GRAY, anchor="rm")
    else:
        d.text((W - MX, 87), right_label, font=F_META, fill=GRAY, anchor="rm")


def draw_formula(d, text, y=822, max_w=950):
    runs = []
    for ch in text:
        kind = "zh" if _is_cjk(ch) else "en"
        if runs and runs[-1][0] == kind:
            runs[-1][1] += ch
        else:
            runs.append([kind, ch])
    size_en, size_zh = 42, 34
    while True:
        fe = ImageFont.truetype(LIB_SERIF_B, size_en)
        fz = ImageFont.truetype(SANS_BOLD, size_zh)
        total = sum((fz if k == "zh" else fe).getlength(s) for k, s in runs)
        if total <= max_w or size_en <= 30:
            break
        size_en -= 1; size_zh = max(24, size_zh - 1)
    x = MX
    for k, s in runs:
        f = fz if k == "zh" else fe
        d.text((x, y), s, font=f, fill=INK, anchor="lm")
        x += f.getlength(s)
    return size_en


def render_item(it):
    img, d = base_canvas()
    header(d, "SENTENCE", f"{it['id']:02d} / 10")
    B.draw_bean(img, MX + 10, 86, 21, 12)

    y = 160
    kick = f"LONG SENTENCE {it['id']:02d}"
    d.text((MX, y), kick, font=F_LABEL, fill=GREEN, anchor="lm")
    kw = tracked_width(kick, F_LABEL, 4)
    d.rectangle([MX + kw + 22, y, MX + kw + 92, y + 1], fill=GREEN)

    rows = it["rows"]
    n = len(rows)
    lh = {5: 76, 4: 82, 3: 94, 2: 106}.get(n, 72)
    y0 = 371 - (n - 1) * lh / 2
    x_lab, x_txt = MX, 236
    max_w = 1500
    for i, r in enumerate(rows):
        yy = y0 + i * lh
        base_size = 54 if n <= 2 else 50
        if r.get("big"):
            base_size += 2
        size = base_size
        while size > 38 and ImageFont.truetype(LIB_SERIF_B if r.get("bold") else LIB_SERIF, size).getlength(r["text"]) > max_w:
            size -= 1
        font = ImageFont.truetype(LIB_SERIF_B if r.get("bold") else LIB_SERIF, size)
        col = GREEN if r.get("green") else INK
        if r.get("label"):
            d.text((x_lab + (2 if len(r["label"]) == 1 else 0), yy + 2), r["label"], font=F_MARK, fill=GREEN, anchor="lm")
        d.text((x_txt, yy), r["text"], font=font, fill=col, anchor="lm")

    d.rectangle([MX, 582, W - MX, 582], fill=RULE)

    d.text((MX, 618), "大意", font=F_GIST_LABEL, fill=GREEN, anchor="lm")
    gist = clean_zh(it["gist_zh"])
    lines = wrap_cjk(gist, F_ZH, 1480)
    for i, line in enumerate(lines):
        d.text((x_txt, 618 + i * 44), line, font=F_ZH, fill=(32, 32, 32), anchor="lm")

    d.rectangle([MX, 722, W - MX, 722], fill=RULE)

    d.text((MX, 762), "结构一句话", font=F_LABEL, fill=GREEN, anchor="lm")
    draw_formula(d, it["formula"], 822)

    fnote = F_ZH
    note_size = 27
    while note_size > 21 and max(ImageFont.truetype(SANS_MED, note_size, index=2).getlength(s) for s in it["note_lines"]) > 950:
        note_size -= 1
    fnote = ImageFont.truetype(SANS_MED, note_size, index=2)
    for i, line in enumerate(it["note_lines"]):
        d.text((MX, 878 + i * 42), line, font=fnote, fill=MID, anchor="lm")

    xv = 1132
    d.rectangle([xv, 748, xv, 956], fill=RULE)
    xr = 1196
    d.text((xr, 762), "记住这两个", font=F_LABEL, fill=GREEN, anchor="lm")
    for i, p in enumerate(it["phrases"]):
        yp = 822 + i * 88
        size = 36
        fp = ImageFont.truetype(C059_BI, size)
        while fp.getlength(p["en"]) > (W - MX - xr - 12) and size > 24:
            size -= 1
            fp = ImageFont.truetype(C059_BI, size)
        d.text((xr, yp), p["en"], font=fp, fill=YELLOW, anchor="lm")
        d.text((xr, yp + 38), p["zh"], font=F_PHRASE_ZH, fill=(92, 92, 92), anchor="lm")

    out = os.path.join(OUT, f"card{it['id']:02d}.png")
    img.save(out, optimize=True)
    return out, [len(lines), n]


def render_summary(sc):
    img, d = base_canvas()
    header(d, "WRAP-UP", "")
    B.draw_bean(img, MX + 10, 86, 21, 12)

    y = 160
    kick = "FIVE PATTERNS TO TAKE AWAY"
    d.text((MX, y), kick, font=F_LABEL, fill=GREEN, anchor="lm")
    kw = tracked_width(kick, F_LABEL, 4)
    d.rectangle([MX + kw + 22, y, MX + kw + 92, y + 1], fill=GREEN)

    d.text((MX, 252), "句型速记", font=F_SERRAT, fill=INK, anchor="lm")
    d.text((W - MX, 262), "Take these five, reuse them tonight.", font=F_SUB_IT, fill=(118, 118, 118), anchor="rm")
    d.rectangle([MX, 330, W - MX, 330], fill=RULE)

    items = sc["summary"]["items"]
    y0, step = 386, 116
    for i, it in enumerate(items):
        yy = y0 + i * step
        d.text((MX, yy), f"{i+1:02d}", font=F_SUM_NO, fill=GREEN, anchor="lm")
        size = 42
        fe = ImageFont.truetype(LIB_SERIF_B, size)
        while fe.getlength(it["en"]) > 1510 and size > 30:
            size -= 1
            fe = ImageFont.truetype(LIB_SERIF_B, size)
        d.text((232, yy - 2), it["en"], font=fe, fill=INK, anchor="lm")
        d.text((232, yy + 42), it["zh"], font=F_SUM_ZH, fill=MID, anchor="lm")
        d.text((W - MX, yy + 42), it["src"], font=F_META, fill=GRAY, anchor="rm")
        if i < len(items) - 1:
            d.rectangle([MX, yy + 78, W - MX, yy + 78], fill=(238, 238, 238))

    out = os.path.join(OUT, "summary.png")
    img.save(out, optimize=True)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    sc = json.load(open(os.path.join(BASE, "part2_script.json"), encoding="utf-8"))
    for it in sc["items"]:
        out, info = render_item(it)
        print(out, info)
    print(render_summary(sc))


if __name__ == "__main__":
    main()
