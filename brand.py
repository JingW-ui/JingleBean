#!/usr/bin/env python3
"""Jingle Bean brand kit: the bean glyph (with its signature crease) and the two-tone wordmark.

Wordmark:  Jingle  (C059 Bold, upright)   Bean  (C059 Bold Italic)  +  a tilted green bean as the full stop.
The same look is shared by the big intro card, the header/footer bean icon and the end card.
"""
import math

from PIL import Image, ImageDraw, ImageFont

GREEN = (16, 138, 92)
INK = (12, 12, 12)

U = "/usr/share/fonts/opentype/urw-base35/"
BRAND_FONT_J = U + "C059-Bold.otf"        # "Jingle"
BRAND_FONT_B = U + "C059-BdIta.otf"       # "Bean"
BRAND_FONT_BI = U + "C059-BdIta.otf"      # end-card italic display

BRAND_A = "Jingle"
BRAND_B = "Bean"
BRAND_BEAN_ASPECT = (0.43, 0.255)         # bean width / height as a fraction of the wordmark size
BRAND_GAP_WORD = 0.235                    # gap between "Jingle" and "Bean"
BRAND_GAP_BEAN = 0.065                    # gap between "Bean" and the bean
BRAND_BEAN_RISE = 0.078                   # bean centre above the baseline
BRAND_BEAN_ANGLE = -30                    # degrees, counter-clockwise (tilted like a real bean)


def bean_tile(w, h, color=GREEN, crease=True, ss=4, crease_ratio=0.105):
    """RGBA tile of a tilted-able coffee bean: filled ellipse + white S-shaped crease, supersampled."""
    w = max(4, int(round(w)))
    h = max(4, int(round(h)))
    pad = int(math.ceil(0.24 * max(w, h)))
    W, H, P = w * ss, h * ss, pad * ss
    tile = Image.new("RGBA", (W + 2 * P, H + 2 * P), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.ellipse([P, P, P + W, P + H], fill=tuple(color) + (255,))
    if crease and h >= 7:
        cw = max(2, int(round(h * crease_ratio * ss)))
        n = 80
        pts = []
        for i in range(n + 1):
            t = i / n
            x = P + W * (0.16 + 0.68 * t)
            y = P + H * (0.5 + 0.13 * math.sin((t - 0.5) * 2 * math.pi))
            pts.append((x, y))
        d.line(pts, fill=(255, 255, 255, 255), width=cw, joint="curve")
        r = cw / 2
        for (x, y) in (pts[0], pts[-1]):
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 255))
    return tile.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)


def paste_tile(img, tile, cx, cy, angle=0.0, alpha=1.0):
    """Rotate a tile around its centre and paste it centred on (cx, cy) with optional opacity."""
    t = tile.rotate(angle, resample=Image.BICUBIC, expand=True) if angle else tile
    if alpha < 0.999:
        a = t.split()[3].point(lambda v: int(v * max(0.0, alpha)))
        t = t.copy()
        t.putalpha(a)
    img.paste(t, (int(round(cx - t.width / 2)), int(round(cy - t.height / 2))), t)
    return t


def draw_bean(img, cx, cy, w, h, angle=BRAND_BEAN_ANGLE, color=GREEN, crease=True, alpha=1.0):
    """Brand bean icon (used in header / footer / end card)."""
    return paste_tile(img, bean_tile(w, h, color=color, crease=crease), cx, cy, angle, alpha)


class Wordmark:
    """Layout of the 'Jingle Bean 🫘' lockup for a given font size (px) and horizontal centre."""

    def __init__(self, size, cx, base):
        self.size = size
        self.fa = ImageFont.truetype(BRAND_FONT_J, size)
        self.fb = ImageFont.truetype(BRAND_FONT_B, size)
        self.letters = []                     # (char, font, x)
        tot = self.fa.getlength(BRAND_A) + self.fb.getlength(BRAND_B)
        bw, bh = BRAND_BEAN_ASPECT[0] * size, BRAND_BEAN_ASPECT[1] * size
        gap_w, gap_b = BRAND_GAP_WORD * size, BRAND_GAP_BEAN * size
        total = tot + gap_w + gap_b + bw
        x = cx - total / 2
        self.x_left, self.x_right = x, x + total
        for k, ch in enumerate(BRAND_A):
            self.letters.append((ch, self.fa, x + self.fa.getlength(BRAND_A[:k])))
        xb = x + self.fa.getlength(BRAND_A) + gap_w
        for k, ch in enumerate(BRAND_B):
            self.letters.append((ch, self.fb, xb + self.fb.getlength(BRAND_B[:k])))
        self.bean_w, self.bean_h = bw, bh
        self.bean_cx = xb + self.fb.getlength(BRAND_B) + gap_b + bw / 2
        self.bean_cy = base - BRAND_BEAN_RISE * size
        self.base = base

    def draw_letters(self, d, fill=INK, only=None):
        for k, (ch, font, x) in enumerate(self.letters):
            if only is not None and k != only:
                continue
            d.text((x, self.base), ch, font=font, fill=fill, anchor="ls")

    def draw(self, img, d, fill=INK):
        self.draw_letters(d, fill=fill)
        paste_tile(img, bean_tile(self.bean_w, self.bean_h), self.bean_cx, self.bean_cy, BRAND_BEAN_ANGLE)