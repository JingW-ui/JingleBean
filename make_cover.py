#!/usr/bin/env python3
"""Jingle Bean 居中封面生成器（1920×1200）。

读取 cover_config.json，生成与第 01 期定稿一致的居中版式封面：
  - 顶部：小豆形品牌标
  - 中上部：居中英文标题（可混排 C059 Bold / C059 Bold Italic 放大强调词）
  - 英文标题正下方：居中中文字幕（Noto Serif CJK Bold，重点词品牌绿）
  - 底部：背景图中的主题静物（由背景图自带，建议位于下方居中、留白充足）

用法：
  python3 make_cover.py --config cover_config.json
  python3 make_cover.py --config cover_config.json --out 封面输出/自定义.png
"""
import argparse
import json
import os
import sys
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import brand as B

FONT_C059_BOLD = "/usr/share/fonts/opentype/urw-base35/C059-Bold.otf"
FONT_C059_ITALIC = "/usr/share/fonts/opentype/urw-base35/C059-BdIta.otf"
FONT_CN_SERIF_BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"


def load_rgb(v):
    if isinstance(v, str):
        s = v.lstrip("#")
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(v)


def runs_width(runs):
    return sum(f.getlength(t) for t, f, c in runs)


def draw_centered(d, cx, baseline, runs):
    """runs: [(text, font, fill)]；按整行宽度水平居中。"""
    cur = cx - runs_width(runs) / 2
    for t, f, c in runs:
        d.text((cur, baseline), t, font=f, fill=c, anchor="ls")
        cur += f.getlength(t)


def resolve_path(p, cfg_dir):
    if os.path.isabs(p):
        return p
    cand = os.path.join(cfg_dir, p)
    if os.path.exists(cand):
        return cand
    return os.path.join(BASE, p)


def render(cfg, cfg_dir, out_path):
    W, H = cfg.get("canvas", [1920, 1200])
    cx = cfg.get("center_x", W / 2)
    colors = {
        "ink": load_rgb(cfg.get("colors", {}).get("ink", [12, 12, 12])),
        "accent": load_rgb(cfg.get("colors", {}).get("accent", [16, 138, 92])),
    }
    bg_path = resolve_path(cfg["background"], cfg_dir)
    base = Image.open(bg_path).convert("RGB")
    if base.size != (W, H):
        base = base.resize((W, H), Image.LANCZOS)

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # 小豆形品牌标
    mark = cfg.get("brand_mark", {})
    if mark.get("enabled", True):
        B.draw_bean(
            ov,
            mark.get("x", cx), mark.get("y", 145),
            mark.get("w", 52), mark.get("h", 30),
            angle=mark.get("angle", -30),
            color=load_rgb(mark.get("color", colors["accent"])),
            crease=True,
        )

    # 英文标题
    title_size = cfg.get("title_size", 128)
    accent_italic_size = cfg.get("accent_italic_size", 166)
    font_map = {
        "regular": lambda: ImageFont.truetype(FONT_C059_BOLD, title_size),
        "accent": lambda: ImageFont.truetype(FONT_C059_BOLD, title_size),
        "accent_italic": lambda: ImageFont.truetype(FONT_C059_ITALIC, accent_italic_size),
        "italic": lambda: ImageFont.truetype(FONT_C059_ITALIC, title_size),
    }
    baselines = cfg.get("title_baselines", [332, 472])
    for line, baseline in zip(cfg["title_lines"], baselines):
        runs = []
        for seg in line:
            style = seg.get("style", "regular")
            color = colors["accent"] if style in ("accent", "accent_italic") else colors["ink"]
            runs.append((seg["text"], font_map[style](), color))
        draw_centered(d, cx, baseline, runs)

    # 中文字幕
    sub_size = cfg.get("subtitle_size", 82)
    sub_font_ink = ImageFont.truetype(FONT_CN_SERIF_BOLD, sub_size, index=2)
    runs = []
    for seg in cfg["subtitle"]:
        color = colors["accent"] if seg.get("style") == "accent" else colors["ink"]
        runs.append((seg["text"], sub_font_ink, color))
    draw_centered(d, cx, cfg.get("subtitle_baseline", 606), runs)

    final = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    final.save(out_path, optimize=True)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.join(BASE, "cover_config.json"), help="封面配置文件路径")
    ap.add_argument("--out", default=None, help="覆盖配置中的 output 路径")
    a = ap.parse_args()
    cfg_path = os.path.abspath(a.config)
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    cfg_dir = os.path.dirname(cfg_path)
    out = a.out or resolve_path(cfg.get("output", "封面输出/cover.png"), cfg_dir)
    p = render(cfg, cfg_dir, out)
    print(p)
    print("size: 1920x1200")


if __name__ == "__main__":
    main()
