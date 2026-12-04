#!/usr/bin/env python3
"""Profilbild für den TikTok-Account „Block Cartoon“ (1080x1080, rund zugeschnitten sicher).
  python3 produktion/profilbild.py   → branding/profilbild_blockcartoon.png (+ Vorschau rund)
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import cartoon as C  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
S = 1080


def make():
    bg = C.background("block")  # 1080x1920 → oberen Teil mit Plattenbauten nehmen
    img = bg.crop((0, 380, 1080, 1460)).filter(ImageFilter.GaussianBlur(3))
    img = Image.blend(img, Image.new("RGB", img.size, (10, 8, 24)), 0.35)
    # Lichtkreis hinter den Figuren
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([180, 120, 900, 840], fill=(255, 150, 60, 70))
    img = Image.alpha_composite(img.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(80))).convert("RGB")
    # Figuren: Tarek & Jonas hinten, Hakan, Mo vorne in der Mitte
    big = Image.new("RGB", (S, 1920))
    big.paste(img, (0, 0))
    C.draw_char(big, "Hakan", 250, 470, 135, 0.4, mood="cold", gaze=(1, 0))
    C.draw_char(big, "Tarek", 830, 470, 135, 0.4, mood="smirk", gaze=(-1, 0))
    C.draw_char(big, "Mo", 540, 520, 205, 0.4, mood="cold", gaze=(0, 0))
    out = big.crop((0, 0, S, S))
    d = ImageDraw.Draw(out)
    # Schriftzug
    d.rectangle([0, 800, S, S], fill=(14, 12, 20))
    d.line([(0, 800), (S, 800)], fill=(255, 60, 110), width=10)
    f1 = ImageFont.truetype(C.FONT_B, 150)
    f2 = ImageFont.truetype(C.FONT_B, 64)
    for text, f, y, col in (("BLOCK", f1, 800, (255, 214, 70)), ("CARTOON", f2, 950, (255, 255, 255))):
        w = d.textlength(text, font=f)
        d.text(((S - w) / 2, y), text, font=f, fill=col, stroke_width=8, stroke_fill=(0, 0, 0))
    dest = ROOT / "branding" / "profilbild_blockcartoon.png"
    out.save(dest)
    # Vorschau: wie TikTok es rund anzeigt
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, S, S], fill=255)
    prev = Image.new("RGB", (S, S), (255, 255, 255))
    prev.paste(out, (0, 0), mask)
    prev.save(ROOT / "branding" / "profilbild_vorschau_rund.png")
    print("→", dest.relative_to(ROOT))


if __name__ == "__main__":
    make()
