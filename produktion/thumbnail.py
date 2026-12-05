#!/usr/bin/env python3
"""TikTok-Thumbnails (1080x1920) für Block Cartoon. Alles Wichtige liegt in der Mitte (Profil-Raster schneidet auf ~3:4).
  python3 produktion/thumbnail.py s2-folge-01   → branding/thumbnail_s2-folge-01.png (+ Vorschau Raster)
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import cartoon as C  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
W, H = C.W, C.H


def text_c(d, y, text, size, fill, stroke=10, stroke_fill=(0, 0, 0), max_w=1000):
    f = ImageFont.truetype(C.FONT_B, size)
    while d.textlength(text, font=f) > max_w and size > 40:  # Schrift an die Breite anpassen
        size -= 6
        y += 3
        f = ImageFont.truetype(C.FONT_B, size)
    w = d.textlength(text, font=f)
    d.text(((W - w) / 2, y), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)


def s2_folge01():
    img = C.background("block").filter(ImageFilter.GaussianBlur(6))
    img = Image.blend(img, Image.new("RGB", (W, H), (40, 0, 8)), 0.45)  # dunkles Rot = Gefahr
    # Rashid groß links-oben, Mo geschockt rechts-unten
    C.draw_char(img, "Rashid", 380, 720, 250, 0.3, mood="cold", gaze=(1, 0.3))
    C.draw_char(img, "Mo", 800, 1060, 190, 0.3, mood="shock", gaze=(-1, -0.4), tear=True)
    d = ImageDraw.Draw(img)
    # roter Balken + Titel
    d.rectangle([0, 1300, W, 1490], fill=(200, 20, 40))
    text_c(d, 1288, "7 TAGE", 190, (255, 255, 255), stroke=12)
    text_c(d, 1510, "oder sein Cousin ist weg", 62, (255, 220, 80), stroke=8)
    # Folge-Schild oben
    d.rounded_rectangle([330, 250, 750, 360], 55, fill=(14, 12, 20), outline=(255, 60, 110), width=6)
    text_c(d, 262, "FOLGE 1", 72, (255, 255, 255), stroke=0)
    text_c(d, 390, "16 BARS", 60, (255, 214, 70), stroke=8)
    return img


def s2_thumb(folge, big, small, title, sub, tint=(40, 0, 8), bg="block"):
    """Einheitliches Staffel-2-Thumbnail: große Figur links, geschockte Figur rechts, roter Titelbalken."""
    img = C.background(bg).filter(ImageFilter.GaussianBlur(6))
    img = Image.blend(img, Image.new("RGB", (W, H), tint), 0.45)
    name, kw = big
    C.draw_char(img, name, 380, 720, 250, 0.3, **kw)
    name, kw = small
    C.draw_char(img, name, 800, 1060, 190, 0.3, **kw)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1300, W, 1490], fill=(200, 20, 40))
    text_c(d, 1288, title, 190, (255, 255, 255), stroke=12)
    text_c(d, 1510, sub, 62, (255, 220, 80), stroke=8)
    d.rounded_rectangle([330, 250, 750, 360], 55, fill=(14, 12, 20), outline=(255, 60, 110), width=6)
    text_c(d, 262, f"FOLGE {folge}", 72, (255, 255, 255), stroke=0)
    text_c(d, 390, "16 BARS · 7 TAGE", 56, (255, 214, 70), stroke=8)
    return img


def s2_folge02():
    return s2_thumb(2, ("Jonas", dict(mood="sad", card=True, gaze=(1, 1))),
                    ("Mo", dict(mood="shock", tear=True, gaze=(-1, -0.4))), "NOCH 6 TAGE", "Mein bester Freund?!")


def s2_folge03():
    return s2_thumb(3, ("Mo", dict(mood="angry", tear=True, gaze=(1, 0.3))),
                    ("Jonas", dict(mood="sad", gaze=(-1, 0.5))), "NOCH 5 TAGE", "Mein Song ist weg?!", bg="stairs")


def s2_folge04():
    return s2_thumb(4, ("Emre", dict(mood="smirk", rap=True, gaze=(1, 0.3))),
                    ("Mo", dict(mood="angry", tear=True, gaze=(-1, -0.4))), "NOCH 4 TAGE", "Er klaut meinen Song?!", bg="studio")


def main(key):
    img = {"s2-folge-04": s2_folge04, "s2-folge-01": s2_folge01, "s2-folge-02": s2_folge02, "s2-folge-03": s2_folge03}[key]()
    out = ROOT / "branding" / f"thumbnail_{key}.png"
    img.save(out)
    # Vorschau: Ausschnitt wie im Profil-Raster (3:4, mittig)
    grid = img.crop((0, (H - int(W * 4 / 3)) // 2, W, (H - int(W * 4 / 3)) // 2 + int(W * 4 / 3)))
    grid.resize((360, 480)).save(ROOT / "branding" / f"thumbnail_{key}_raster_vorschau.png")
    print("→", out.relative_to(ROOT))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "s2-folge-01")
