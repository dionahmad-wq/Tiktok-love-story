#!/usr/bin/env python3
"""2D-Cartoon-Renderer für „2:14 Uhr“: gezeichnete Figuren mit Mundbewegung beim Sprechen,
Blinzeln, Augenbrauen je nach Emotion, Kopfbewegung, Kamerafahrten und Untertiteln.
Kostenlos, offline. Liegt eine Audiodatei pro Zeile vor, wird die Dauer daran angepasst.

  python3 produktion/cartoon.py demo
"""
import math
import random
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
OUTLINE = (25, 18, 22)

CHARS = {
    "Sami": dict(skin=(198, 142, 102), hair=(38, 26, 20), hair_style="curly", beard="stubble",
                 top=(34, 32, 36), inner=(236, 228, 210), inner_style="hoodie", chain=False, lapels=True,
                 name_color=(255, 200, 90)),
    "Mert": dict(skin=(222, 172, 132), hair=(52, 36, 26), hair_style="sidepart", beard=None,
                 top=(201, 176, 136), inner=(245, 245, 245), inner_style="tee", chain=False, lapels=True,
                 name_color=(255, 140, 195)),
    "Karim": dict(skin=(188, 132, 92), hair=(18, 16, 16), hair_style="fade", beard="full",
                  top=(22, 22, 26), inner=(22, 22, 26), inner_style="track", chain=True,
                  name_color=(110, 185, 255)),
    "Dragan": dict(skin=(205, 160, 125), hair=(30, 26, 24), hair_style="buzz", beard="stubble",
                   top=(26, 28, 30), inner=(110, 110, 116), inner_style="hoodie", chain=False,
                   name_color=(150, 240, 150)),
    # ---- Serie 2 „16 BARS“
    "Mo": dict(skin=(176, 120, 84), hair=(26, 20, 18), hair_style="beanie", hat=(150, 30, 40), beard=None,
               top=(84, 96, 58), inner=(240, 238, 232), inner_style="hoodie", chain=False,
               name_color=(255, 160, 60)),
    "Hakan": dict(skin=(192, 140, 104), hair=(34, 30, 30), hair_style="bald", beard="full", beard_color=(70, 66, 66),
                  top=(18, 18, 20), inner=(40, 40, 44), inner_style="turtleneck", chain=True, chain_color=(235, 190, 70),
                  lapels=True, name_color=(255, 205, 70)),
    "Tarek": dict(skin=(200, 146, 106), hair=(20, 16, 14), hair_style="fade_line", beard="stubble",
                  top=(170, 28, 34), inner=(170, 28, 34), inner_style="track", chain=True,
                  name_color=(255, 80, 80)),
    "Jonas": dict(skin=(234, 196, 164), hair=(196, 160, 96), hair_style="messy", beard=None,
                  top=(120, 124, 132), inner=(230, 230, 230), inner_style="hoodie", chain=False, headphones=True,
                  name_color=(120, 210, 255)),
    # Staffel 2
    "Ilyas": dict(skin=(184, 128, 90), hair=(16, 14, 14), hair_style="curly_short", beard="stubble", scar=True,
                  top=(28, 40, 78), inner=(20, 20, 24), inner_style="hoodie", chain=False, puffer=True,
                  name_color=(60, 230, 210)),
    "Rashid": dict(skin=(196, 150, 112), hair=(120, 116, 112), hair_style="sidepart", beard="full", beard_color=(130, 126, 122),
                   top=(30, 56, 42), inner=(24, 24, 26), inner_style="turtleneck", chain=False, lapels=True,
                   name_color=(200, 50, 60)),
    "Emre": dict(skin=(206, 152, 110), hair=(24, 18, 16), hair_style="middle", beard=None,
                 top=(240, 196, 40), inner=(30, 30, 34), inner_style="tee", chain=False, bag=True,
                 name_color=(255, 235, 80)),
    "Vito": dict(skin=(214, 168, 130), hair=(28, 24, 22), hair_style="slick", beard="goatee",
                 top=(196, 172, 130), inner=(248, 248, 246), inner_style="shirt", chain=False, lapels=True,
                 name_color=(200, 140, 255)),
}


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


# ---------------------------------------------------------------- Hintergrund
def background(kind, seed=1):
    """dusk = goldene Stunde, night = Neon-Nacht, rooftop = Parkhausdach, empty = leere Terrasse, dark = Handy-Dunkel."""
    rnd = random.Random(seed)
    if kind in BG2:
        return BG2[kind](rnd)
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    top, bot = {"night": ((30, 26, 70), (120, 50, 90)), "dusk": ((250, 170, 90), (255, 215, 140)),
                "rooftop": ((22, 34, 70), (70, 90, 140)), "empty": ((8, 6, 12), (40, 10, 18)),
                "dark": ((4, 4, 8), (14, 14, 26))}[kind]
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))
    if kind == "dark":
        for _ in range(26):  # Bokeh
            x, y, r = rnd.randint(0, W), rnd.randint(0, 1300), rnd.randint(20, 60)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(70, 60, 40))
        return img.filter(ImageFilter.GaussianBlur(14))
    sky_y = 1250 if kind != "rooftop" else 1150
    bcol = {"dusk": (150, 90, 80), "night": (28, 24, 48), "rooftop": (18, 22, 44), "empty": (14, 10, 16)}[kind]
    lit = {"dusk": 0.15, "night": 0.45, "rooftop": 0.55, "empty": 0.12}[kind]
    x = -40
    while x < W:
        bw, bh = rnd.randint(90, 190), rnd.randint(500, 1150) + (250 if kind == "rooftop" else 0)
        d.rectangle([x, sky_y - bh, x + bw, 1400], fill=bcol)
        for wy in range(sky_y - bh + 30, sky_y + 100, 46):
            for wx in range(x + 14, x + bw - 20, 34):
                if rnd.random() < lit:
                    d.rectangle([wx, wy, wx + 16, wy + 24], fill=(255, 214, 120))
        x += bw + rnd.randint(6, 30)
    if kind in ("night", "dusk", "empty"):
        neon = (255, 60, 140) if kind != "empty" else (255, 40, 40)
        d.rounded_rectangle([90, 560, 520, 700], 26, outline=neon, width=10)
        d.text((128, 576), "SHISHA", font=ImageFont.truetype(FONT_B, 92), fill=shade(neon, 1.0))
    if kind in ("night", "dusk"):
        for i in range(14):
            lx = 40 + i * 76
            ly = 330 + int(40 * math.sin(i / 13 * math.pi))
            d.ellipse([lx - 12, ly - 12, lx + 12, ly + 12], fill=rnd.choice([(255, 220, 120), (255, 120, 150), (140, 220, 255)]))
    img = img.filter(ImageFilter.GaussianBlur(5))
    d = ImageDraw.Draw(img)
    if kind == "rooftop":
        d.rectangle([0, 1300, W, H], fill=(70, 72, 80))
        for x0 in range(-200, W, 260):
            d.line([(x0 + 300, 1300), (x0, H)], fill=(235, 235, 235), width=10)
        d.rectangle([0, 1180, W, 1300], fill=(110, 115, 125))
        d.line([(0, 1180), (W, 1180)], fill=(150, 155, 165), width=8)
    else:
        floor = {"dusk": (110, 70, 50), "night": (60, 34, 40), "empty": (24, 18, 20)}[kind]
        d.rectangle([0, 1400, W, H], fill=floor)
        for y in range(1420, H, 70):
            d.line([(0, y), (W, y)], fill=shade(floor, 0.8), width=4)
    if kind == "empty":  # schiefe leere Stühle
        for cx0 in (180, 870):
            d.line([(cx0 - 60, 1500), (cx0 - 80, 1700)], fill=(70, 60, 60), width=10)
            d.line([(cx0 + 60, 1480), (cx0 + 90, 1690)], fill=(70, 60, 60), width=10)
            d.rectangle([cx0 - 70, 1470, cx0 + 70, 1500], fill=(80, 68, 68))
    return img


# ---------------------------------------------------------------- Hintergründe Serie 2 („16 BARS“)
def gradient(d, top, bot, y0=0, y1=H):
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0)
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))


def bg_block(rnd):
    """Hof zwischen Plattenbauten, Nacht: Laterne, Graffiti-Mauer, Basketballkorb."""
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    gradient(d, (10, 14, 34), (46, 40, 78))
    for _ in range(40):
        x, y = rnd.randint(0, W), rnd.randint(0, 500)
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(200, 200, 230))
    for x0, w_, h_ in ((-60, 520, 1150), (520, 640, 1000)):  # zwei Plattenbauten
        top = 1380 - h_
        d.rectangle([x0, top, x0 + w_, 1380], fill=(58, 60, 74))
        for wy in range(top + 40, 1330, 78):
            d.line([(x0, wy + 58), (x0 + w_, wy + 58)], fill=(48, 50, 62), width=6)  # Balkonkanten
            for wx in range(x0 + 30, x0 + w_ - 40, 92):
                r_ = rnd.random()
                col = (255, 206, 120) if r_ < 0.28 else (120, 170, 255) if r_ < 0.36 else (26, 28, 40)
                d.rectangle([wx, wy, wx + 46, wy + 42], fill=col)
    img = img.filter(ImageFilter.GaussianBlur(5))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1380, W, H], fill=(44, 44, 52))  # Asphalt
    for y in range(1400, H, 80):
        d.line([(0, y), (W, y)], fill=(38, 38, 46), width=3)
    d.rectangle([0, 1250, W, 1390], fill=(92, 88, 96))  # Mauer mit Graffiti
    for i in range(9):
        x = 40 + i * 120 + rnd.randint(-20, 20)
        col = rnd.choice([(255, 90, 160), (90, 220, 255), (255, 210, 60), (120, 255, 140)])
        d.arc([x, 1270, x + 150, 1380], rnd.randint(150, 200), rnd.randint(330, 390), fill=col, width=14)
    d.text((620, 1268), "16", font=ImageFont.truetype(FONT_B, 96), fill=(255, 230, 80), stroke_width=6, stroke_fill=(30, 20, 40))
    # Laterne mit Lichtkegel
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.polygon([(905, 520), (620, 1700), (1180, 1700)], fill=(255, 220, 140, 40))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    d = ImageDraw.Draw(img)
    d.rectangle([960, 500, 978, 1420], fill=(30, 30, 36))
    d.line([(969, 505), (905, 505)], fill=(30, 30, 36), width=14)
    d.ellipse([880, 495, 930, 535], fill=(255, 236, 170))
    # Basketballkorb links
    d.rectangle([60, 820, 76, 1400], fill=(30, 30, 36))
    d.rectangle([40, 760, 220, 880], outline=(230, 230, 230), width=8)
    d.ellipse([110, 870, 200, 900], outline=(230, 110, 40), width=8)
    return img


def bg_studio(rnd):
    """Tonstudio: Schaumstoff-Wände, LED-Leiste, Boxen, Mikro, Bildschirm mit Wellenform."""
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    gradient(d, (24, 14, 40), (44, 22, 60), 0, 1400)
    for y in range(160, 1300, 110):  # Akustik-Schaumstoff
        for x in range(0, W, 110):
            d.rectangle([x + 4, y + 4, x + 104, y + 104], fill=(34, 22, 52))
            d.polygon([(x + 8, y + 100), (x + 54, y + 10), (x + 100, y + 100)], fill=(40, 26, 60))
    d.rectangle([0, 120, W, 140], fill=(255, 60, 120))  # LED-Leiste
    d.rectangle([300, 420, 780, 720], fill=(14, 14, 20), outline=(60, 60, 70), width=10)  # Bildschirm
    pts = [(320 + i * 4, 570 + int(90 * math.sin(i / 5) * math.sin(i / 23) * rnd.random())) for i in range(115)]
    d.line(pts, fill=(90, 200, 255), width=4)
    for bx in (150, 930):  # Boxen
        d.rectangle([bx - 70, 640, bx + 70, 880], fill=(20, 20, 24), outline=(60, 60, 70), width=6)
        d.ellipse([bx - 50, 760, bx + 50, 860], fill=(40, 40, 48), outline=(90, 90, 100), width=4)
        d.ellipse([bx - 22, 670, bx + 22, 714], fill=(40, 40, 48), outline=(90, 90, 100), width=4)
    img = img.filter(ImageFilter.GaussianBlur(4))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1400, W, H], fill=(30, 22, 30))
    for y in range(1420, H, 70):
        d.line([(0, y), (W, y)], fill=(24, 18, 24), width=4)
    return img


def bg_backroom(rnd):
    """Hakans Hinterzimmer: warme Wand, Hängelampe, Regal mit Kartons, Jalousie."""
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    gradient(d, (40, 28, 22), (86, 58, 40), 0, 1400)
    for x in range(0, W, 140):
        d.line([(x, 0), (x, 1400)], fill=(52, 36, 28), width=4)
    d.rectangle([660, 360, 1000, 700], fill=(20, 24, 40), outline=(30, 22, 18), width=14)  # Fenster mit Jalousie
    for y in range(380, 690, 26):
        d.line([(670, y), (990, y)], fill=(120, 110, 100), width=8)
    for sy in (880, 1080):  # Regal
        d.rectangle([40, sy, 460, sy + 16], fill=(60, 40, 28))
        x = 60
        while x < 420:
            bw = rnd.randint(70, 120)
            d.rectangle([x, sy - rnd.randint(60, 120), x + bw, sy], fill=rnd.choice([(150, 116, 80), (130, 100, 70), (170, 136, 96)]))
            x += bw + 8
    d.rectangle([60, 300, 300, 640], fill=(70, 50, 40), outline=(30, 22, 18), width=10)  # Bilderrahmen
    d.ellipse([120, 380, 240, 540], fill=(110, 80, 60))
    img = img.filter(ImageFilter.GaussianBlur(4))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1400, W, H], fill=(54, 36, 28))
    for y in range(1420, H, 70):
        d.line([(0, y), (W, y)], fill=(44, 30, 22), width=4)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.polygon([(540, 300), (60, 1800), (1020, 1800)], fill=(255, 200, 120, 34))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    d = ImageDraw.Draw(img)
    d.line([(540, 0), (540, 240)], fill=(20, 20, 20), width=6)
    d.polygon([(470, 300), (610, 300), (580, 240), (500, 240)], fill=(40, 70, 50), outline=OUTLINE)
    d.ellipse([520, 286, 560, 316], fill=(255, 230, 160))
    return img


def bg_stairs(rnd):
    """Treppenhaus: grünlich-graue Wand, Stufen, Geländer, Briefkästen, Neonröhre."""
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    gradient(d, (62, 74, 70), (40, 48, 46))
    d.rectangle([0, 900, W, 1400], fill=(52, 72, 64))  # Ölfarbe unten
    d.line([(0, 900), (W, 900)], fill=(30, 40, 36), width=6)
    for i in range(9):  # Treppe nach oben rechts
        x, y = 560 + i * 60, 1400 - i * 70
        d.rectangle([x, y - 70, W, y], fill=(110, 110, 108), outline=(70, 70, 70), width=4)
    d.line([(540, 1240), (1080, 610)], fill=(30, 30, 30), width=12)  # Geländer
    for i in range(10):
        x = 560 + i * 56
        d.line([(x, 1240 - i * 65), (x, 1360 - i * 70)], fill=(30, 30, 30), width=6)
    for r_ in range(2):  # Briefkästen
        for c_ in range(4):
            x, y = 60 + c_ * 100, 640 + r_ * 110
            d.rectangle([x, y, x + 88, y + 96], fill=(150, 150, 140), outline=(60, 60, 60), width=4)
            d.rectangle([x + 14, y + 20, x + 74, y + 30], fill=(40, 40, 40))
    d.rectangle([300, 140, 780, 170], fill=(220, 255, 240))  # Neonröhre
    img = img.filter(ImageFilter.GaussianBlur(4))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1400, W, H], fill=(84, 84, 80))
    for x in range(0, W, 120):
        d.line([(x, 1400), (x - 60, H)], fill=(70, 70, 66), width=4)
    return img


BG2 = {"block": bg_block, "studio": bg_studio, "backroom": bg_backroom, "stairs": bg_stairs}


def studio_desk(d, cx, cy, s=1.0):
    d.polygon([(cx - 420 * s, cy), (cx + 420 * s, cy), (cx + 470 * s, cy + 90 * s), (cx - 470 * s, cy + 90 * s)],
              fill=(40, 40, 48), outline=OUTLINE, width=6)
    for i in range(14):  # Fader + LEDs
        x = cx - 380 * s + i * 56 * s
        d.line([(x, cy + 15 * s), (x, cy + 70 * s)], fill=(20, 20, 24), width=6)
        d.rectangle([x - 10 * s, cy + (25 + (i * 17) % 35) * s, x + 10 * s, cy + (35 + (i * 17) % 35) * s], fill=(220, 220, 230))
        d.ellipse([x - 5 * s, cy + 4 * s, x + 5 * s, cy + 12 * s], fill=(80, 255, 120) if i % 3 else (255, 70, 90))
    d.rectangle([cx - 470 * s, cy + 90 * s, cx + 470 * s, cy + 400 * s], fill=(28, 28, 34), outline=OUTLINE, width=6)
    # Vertrag auf dem Pult
    d.polygon([(cx - 60 * s, cy + 10 * s), (cx + 120 * s, cy + 2 * s), (cx + 140 * s, cy + 60 * s), (cx - 50 * s, cy + 70 * s)],
              fill=(245, 242, 230), outline=OUTLINE, width=4)
    for k in range(3):
        d.line([(cx - 30 * s, cy + (22 + k * 14) * s), (cx + 100 * s, cy + (17 + k * 14) * s)], fill=(120, 120, 120), width=3)


def tea_table(d, cx, cy, s=1.0):
    d.rounded_rectangle([cx - 240 * s, cy, cx + 240 * s, cy + 36 * s], 10, fill=(80, 50, 34), outline=OUTLINE, width=6)
    d.rectangle([cx - 26 * s, cy + 36 * s, cx + 26 * s, cy + 300 * s], fill=(64, 40, 28), outline=OUTLINE, width=6)
    for gx in (-120, -40, 60):  # Teegläser
        x = cx + gx * s
        d.polygon([(x - 20 * s, cy - 70 * s), (x + 20 * s, cy - 70 * s), (x + 12 * s, cy), (x - 12 * s, cy)],
                  fill=(190, 80, 40), outline=OUTLINE)
        d.ellipse([x - 24 * s, cy - 6 * s, x + 24 * s, cy + 8 * s], fill=(220, 200, 120), outline=OUTLINE)


def car(d, cx, cy, s=1.0, lights=True):
    """Schwarze Limousine von der Seite, cy = Unterkante der Räder."""
    body = (16, 16, 20)
    d.rounded_rectangle([cx - 360 * s, cy - 150 * s, cx + 360 * s, cy - 50 * s], int(30 * s), fill=body, outline=(70, 70, 80), width=4)
    d.polygon([(cx - 220 * s, cy - 150 * s), (cx - 140 * s, cy - 240 * s), (cx + 140 * s, cy - 240 * s), (cx + 240 * s, cy - 150 * s)],
              fill=body, outline=(70, 70, 80))
    d.polygon([(cx - 190 * s, cy - 155 * s), (cx - 130 * s, cy - 225 * s), (cx + 130 * s, cy - 225 * s), (cx + 205 * s, cy - 155 * s)],
              fill=(40, 50, 70))
    d.line([(cx, cy - 225 * s), (cx, cy - 155 * s)], fill=body, width=int(10 * s))
    for wx in (-230, 230):
        d.ellipse([cx + (wx - 62) * s, cy - 124 * s, cx + (wx + 62) * s, cy], fill=(10, 10, 12), outline=(80, 80, 90), width=4)
        d.ellipse([cx + (wx - 26) * s, cy - 88 * s, cx + (wx + 26) * s, cy - 36 * s], fill=(120, 120, 130))
    if lights:
        d.ellipse([cx + 330 * s, cy - 130 * s, cx + 370 * s, cy - 100 * s], fill=(255, 250, 200))
        d.ellipse([cx - 372 * s, cy - 130 * s, cx - 340 * s, cy - 100 * s], fill=(220, 30, 40))


def shisha_table(d, cx, cy, s=1.0):
    d.rounded_rectangle([cx - 260 * s, cy, cx + 260 * s, cy + 40 * s], 12, fill=(90, 54, 40), outline=OUTLINE, width=6)
    d.rectangle([cx - 30 * s, cy + 40 * s, cx + 30 * s, cy + 300 * s], fill=(70, 42, 32), outline=OUTLINE, width=6)
    # Shisha
    bx = cx + 150 * s
    d.ellipse([bx - 55 * s, cy - 120 * s, bx + 55 * s, cy], fill=(120, 200, 210), outline=OUTLINE, width=6)
    d.rectangle([bx - 10 * s, cy - 300 * s, bx + 10 * s, cy - 110 * s], fill=(200, 160, 60), outline=OUTLINE, width=5)
    d.ellipse([bx - 45 * s, cy - 320 * s, bx + 45 * s, cy - 290 * s], fill=(200, 160, 60), outline=OUTLINE, width=5)


# ---------------------------------------------------------------- Figur
def draw_char(img, name, cx, cy, r, t, talk=0.0, mood="neutral", gaze=(0, 0), blink=False, phone=False, point=False,
              phone_ear=False, tear=False, card=False, rap=False, hand=0, gift=False,
              duffel=False):
    """cx, cy = Kopfmitte, r = Kopfradius."""
    c = CHARS[name]
    d = ImageDraw.Draw(img)
    lw = max(4, int(r * 0.045))
    bob = math.sin(t * 2.1 + hash(name) % 7) * r * 0.015 + talk * r * 0.02
    cy += bob
    # Körper
    sh = r * 1.55
    bb = H + 60 if r >= 200 else cy + r * 2.9  # Close-ups: Körper bis zum Bildrand
    body = [(cx - sh, bb), (cx - sh * 0.95, cy + r * 1.35), (cx - r * 0.35, cy + r * 1.0),
            (cx + r * 0.35, cy + r * 1.0), (cx + sh * 0.95, cy + r * 1.35), (cx + sh, bb)]
    d.polygon(body, fill=c["top"], outline=OUTLINE, width=lw)
    if c["inner_style"] in ("hoodie", "tee"):
        d.polygon([(cx - r * 0.45, cy + r * 1.0), (cx + r * 0.45, cy + r * 1.0), (cx + r * 0.3, cy + r * 2.9),
                   (cx - r * 0.3, cy + r * 2.9)], fill=c["inner"], outline=OUTLINE, width=lw)
        if c["inner_style"] == "hoodie":
            d.arc([cx - r * 0.75, cy + r * 0.75, cx + r * 0.75, cy + r * 1.45], 200, 340, fill=c["inner"], width=int(r * 0.22))
            d.line([(cx - r * 0.15, cy + r * 1.2), (cx - r * 0.18, cy + r * 1.9)], fill=(210, 205, 190), width=lw)
            d.line([(cx + r * 0.15, cy + r * 1.2), (cx + r * 0.18, cy + r * 1.9)], fill=(210, 205, 190), width=lw)
    if c["inner_style"] == "track":
        for sx in (-1, 1):
            d.line([(cx + sx * sh * 0.92, cy + r * 1.4), (cx + sx * sh * 0.99, cy + r * 2.9)], fill=(235, 235, 235), width=lw * 2)
        d.line([(cx, cy + r * 1.05), (cx, cy + r * 2.9)], fill=(70, 70, 76), width=lw)
    if c["inner_style"] == "shirt":  # offenes Hemd unter dem Sakko
        d.polygon([(cx - r * 0.5, cy + r * 1.0), (cx + r * 0.5, cy + r * 1.0), (cx, cy + r * 2.3)],
                  fill=c["inner"], outline=OUTLINE, width=lw)
    if c["inner_style"] == "turtleneck":
        d.polygon([(cx - r * 0.42, cy + r * 1.0), (cx + r * 0.42, cy + r * 1.0), (cx + r * 0.3, cy + r * 2.9),
                   (cx - r * 0.3, cy + r * 2.9)], fill=c["inner"], outline=OUTLINE, width=lw)
    if c.get("lapels"):  # Revers (Lederjacke / Mantel / Sakko)
        lap = shade(c["top"], 0.8)
        for sx in (-1, 1):
            d.polygon([(cx + sx * r * 0.45, cy + r * 1.0), (cx + sx * r * 0.95, cy + r * 1.3), (cx + sx * r * 0.4, cy + r * 2.2)],
                      fill=lap, outline=OUTLINE)
    if c.get("puffer"):  # Steppjacke
        for k in range(1, 5):
            yy = cy + r * (1.25 + k * 0.38)
            d.line([(cx - sh * 0.98, yy), (cx - r * 0.45, yy)], fill=shade(c["top"], 0.7), width=max(2, lw // 2))
            d.line([(cx + r * 0.45, yy), (cx + sh * 0.98, yy)], fill=shade(c["top"], 0.7), width=max(2, lw // 2))
    if c.get("bag"):  # Bauchtasche quer über der Brust
        d.line([(cx - sh * 0.75, cy + r * 1.25), (cx + sh * 0.6, cy + r * 2.5)], fill=(30, 30, 34), width=int(r * 0.12))
        d.rounded_rectangle([cx + r * 0.25, cy + r * 1.95, cx + r * 1.15, cy + r * 2.45], int(r * 0.15), fill=(36, 36, 40),
                            outline=OUTLINE, width=lw)
        d.line([(cx + r * 0.35, cy + r * 2.08), (cx + r * 1.05, cy + r * 2.08)], fill=(200, 200, 200), width=max(2, lw // 2))
    if c["chain"]:
        d.arc([cx - r * 0.55, cy + r * 0.7, cx + r * 0.55, cy + r * 1.75], 20, 160, fill=c.get("chain_color", (215, 220, 230)),
              width=int(lw * 1.6))
    # Hals
    d.rectangle([cx - r * 0.3, cy + r * 0.6, cx + r * 0.3, cy + r * 1.05], fill=shade(c["skin"], 0.85))
    if c["inner_style"] == "turtleneck":
        d.rounded_rectangle([cx - r * 0.36, cy + r * 0.72, cx + r * 0.36, cy + r * 1.1], int(r * 0.08), fill=c["inner"],
                            outline=OUTLINE, width=lw)
        for k in range(3):
            yy = cy + r * (0.82 + k * 0.09)
            d.line([(cx - r * 0.3, yy), (cx + r * 0.3, yy)], fill=shade(c["inner"], 0.7), width=max(2, lw // 2))
    if c.get("headphones"):  # Kopfhörer um den Hals
        d.arc([cx - r * 0.7, cy + r * 0.55, cx + r * 0.7, cy + r * 1.5], 0, 180, fill=(30, 30, 34), width=int(r * 0.1))
        for sx in (-1, 1):
            hx = cx + sx * r * 0.66
            d.ellipse([hx - r * 0.2, cy + r * 0.85, hx + r * 0.2, cy + r * 1.3], fill=(40, 40, 46), outline=OUTLINE, width=lw)
            d.ellipse([hx - r * 0.1, cy + r * 0.96, hx + r * 0.1, cy + r * 1.19], fill=(220, 60, 70))
    # Ohren
    for sx in (-1, 1):
        d.ellipse([cx + sx * r * 0.82 - r * 0.14, cy - r * 0.15, cx + sx * r * 0.82 + r * 0.14, cy + r * 0.25],
                  fill=c["skin"], outline=OUTLINE, width=lw)
    # Kopf
    d.ellipse([cx - r * 0.82, cy - r, cx + r * 0.82, cy + r * 0.95], fill=c["skin"], outline=OUTLINE, width=lw)
    # Bart
    if c["beard"] == "goatee":
        bc = c.get("beard_color", c["hair"])
        d.ellipse([cx - r * 0.24, cy + r * 0.5, cx + r * 0.24, cy + r * 0.9], fill=bc)
        d.ellipse([cx - r * 0.28, cy + r * 0.31, cx + r * 0.28, cy + r * 0.43], fill=bc)
    elif c["beard"]:
        col = shade(c["skin"], 0.72) if c["beard"] == "stubble" else c.get("beard_color", c["hair"])
        d.chord([cx - r * 0.8, cy - r * 0.55, cx + r * 0.8, cy + r * 0.95], 15, 165, fill=col)
        d.ellipse([cx - r * 0.3, cy + r * 0.32, cx + r * 0.3, cy + r * 0.62], fill=c["skin"])  # Mundbereich
    # Haare
    hc = c["hair"]
    st = c["hair_style"]
    if st == "curly":
        rnd = random.Random(3)
        for i in range(34):
            a = math.pi + i / 33 * math.pi
            rr = r * (0.95 + 0.15 * rnd.random())
            px, py = cx + math.cos(a) * rr * 0.92, cy - r * 0.15 + math.sin(a) * rr * 0.95
            cr = r * (0.2 + 0.08 * rnd.random())
            d.ellipse([px - cr, py - cr, px + cr, py + cr], fill=hc)
        for sx in (-1, 1):  # Locken an den Seiten
            for k in range(4):
                px, py = cx + sx * r * (0.85 + 0.05 * k), cy - r * 0.1 + k * r * 0.28
                d.ellipse([px - r * 0.18, py - r * 0.18, px + r * 0.18, py + r * 0.18], fill=hc)
        d.chord([cx - r * 0.85, cy - r * 1.1, cx + r * 0.85, cy + r * 0.3], 180, 360, fill=hc)
    elif st == "sidepart":
        d.chord([cx - r * 0.86, cy - r * 1.12, cx + r * 0.86, cy + r * 0.15], 175, 365, fill=hc)
        d.polygon([(cx - r * 0.86, cy - r * 0.45), (cx + r * 0.2, cy - r * 1.18), (cx + r * 0.9, cy - r * 0.6),
                   (cx + r * 0.4, cy - r * 0.62), (cx - r * 0.5, cy - r * 0.35)], fill=hc)
    elif st == "fade":
        d.chord([cx - r * 0.8, cy - r * 1.05, cx + r * 0.8, cy + r * 0.05], 180, 360, fill=hc)
        for sx in (-1, 1):
            d.polygon([(cx + sx * r * 0.8, cy - r * 0.45), (cx + sx * r * 0.83, cy - r * 0.1),
                       (cx + sx * r * 0.7, cy - r * 0.45)], fill=shade(c["skin"], 0.6))
    elif st == "fade_line":
        d.chord([cx - r * 0.8, cy - r * 1.05, cx + r * 0.8, cy + r * 0.05], 180, 360, fill=hc)
        for sx in (-1, 1):
            d.polygon([(cx + sx * r * 0.8, cy - r * 0.45), (cx + sx * r * 0.83, cy - r * 0.1),
                       (cx + sx * r * 0.7, cy - r * 0.45)], fill=shade(c["skin"], 0.6))
        d.line([(cx - r * 0.62, cy - r * 0.62), (cx - r * 0.2, cy - r * 0.86)], fill=shade(c["skin"], 0.9), width=max(3, lw))
    elif st == "beanie":
        hat = c["hat"]
        d.chord([cx - r * 0.9, cy - r * 1.28, cx + r * 0.9, cy + r * 0.1], 180, 360, fill=hat, outline=OUTLINE, width=lw)
        d.rounded_rectangle([cx - r * 0.92, cy - r * 0.62, cx + r * 0.92, cy - r * 0.36], int(r * 0.08), fill=shade(hat, 0.75),
                            outline=OUTLINE, width=lw)
        for k in range(-4, 5):
            d.line([(cx + k * r * 0.2, cy - r * 0.6), (cx + k * r * 0.2, cy - r * 0.38)], fill=shade(hat, 0.6), width=max(2, lw // 2))
        for sx in (-1, 1):  # Haare unter der Mütze
            d.polygon([(cx + sx * r * 0.82, cy - r * 0.36), (cx + sx * r * 0.84, cy - r * 0.05), (cx + sx * r * 0.7, cy - r * 0.36)], fill=hc)
    elif st == "bald":
        d.arc([cx - r * 0.55, cy - r * 0.9, cx + r * 0.2, cy - r * 0.4], 200, 260, fill=shade(c["skin"], 1.25), width=int(r * 0.07))
    elif st == "slick":
        d.chord([cx - r * 0.84, cy - r * 1.08, cx + r * 0.84, cy + r * 0.0], 180, 360, fill=hc)
        for k in range(5):
            x0 = cx - r * 0.5 + k * r * 0.22
            d.arc([x0 - r * 0.3, cy - r * 1.0, x0 + r * 0.5, cy - r * 0.3], 200, 280, fill=shade(hc, 2.2), width=max(2, lw // 2))
    elif st == "messy":
        d.chord([cx - r * 0.86, cy - r * 1.08, cx + r * 0.86, cy + r * 0.1], 180, 360, fill=hc)
        for k in range(7):
            a = math.pi * (1.05 + k * 0.15)
            bx, by = cx + math.cos(a) * r * 0.78, cy - r * 0.38 + math.sin(a) * r * 0.72
            tx, ty = cx + math.cos(a - 0.15) * r * 1.12, cy - r * 0.38 + math.sin(a - 0.15) * r * 1.0
            d.polygon([(bx - r * 0.16, by), (tx, ty), (bx + r * 0.16, by + r * 0.05)], fill=hc)
        d.polygon([(cx - r * 0.7, cy - r * 0.55), (cx - r * 0.1, cy - r * 0.75), (cx - r * 0.35, cy - r * 0.35)], fill=hc)
    elif st == "curly_short":
        rnd = random.Random(5)
        d.chord([cx - r * 0.84, cy - r * 1.06, cx + r * 0.84, cy + r * 0.05], 180, 360, fill=hc)
        for i in range(22):
            a = math.pi * (1.02 + i / 21 * 0.96)
            px, py = cx + math.cos(a) * r * 0.8, cy - r * 0.3 + math.sin(a) * r * 0.78
            cr = r * (0.13 + 0.05 * rnd.random())
            d.ellipse([px - cr, py - cr, px + cr, py + cr], fill=hc)
    elif st == "middle":
        d.chord([cx - r * 0.86, cy - r * 1.1, cx + r * 0.86, cy + r * 0.1], 180, 360, fill=hc)
        for sx in (-1, 1):
            d.polygon([(cx + sx * r * 0.04, cy - r * 0.95), (cx + sx * r * 0.85, cy - r * 0.55), (cx + sx * r * 0.62, cy - r * 0.35),
                       (cx + sx * r * 0.08, cy - r * 0.62)], fill=hc)
    elif st == "buzz":
        d.chord([cx - r * 0.82, cy - r * 1.02, cx + r * 0.82, cy - r * 0.05], 180, 360, fill=shade(c["skin"], 0.55))
    # Augenbrauen
    ey = cy - r * 0.08
    tilt = {"neutral": 0, "angry": 0.16, "shock": -0.14, "sad": -0.12, "smirk": 0.06, "cold": 0.1,
            "laugh": -0.05, "nervous": -0.08}[mood]
    for sx in (-1, 1):
        x1, x2 = cx + sx * r * 0.55, cx + sx * r * 0.15
        y1 = ey - r * 0.3 - tilt * r * 0.2
        y2 = ey - r * 0.3 + tilt * r * 0.9
        if mood == "smirk" and sx == 1:
            y1 -= r * 0.08
            y2 -= r * 0.08
        d.line([(x1, y1), (x2, y2)], fill=hc, width=int(r * 0.1))
    if c.get("scar"):  # Narbe durch die linke Augenbraue
        d.line([(cx - r * 0.42, ey - r * 0.48), (cx - r * 0.32, ey - r * 0.18)], fill=shade(c["skin"], 1.25), width=max(3, int(r * 0.05)))
    # Augen
    eye_h = {"shock": 0.2, "cold": 0.1, "angry": 0.12}.get(mood, 0.15)
    for sx in (-1, 1):
        ex = cx + sx * r * 0.33
        if mood == "laugh":
            d.arc([ex - r * 0.16, ey - r * 0.08, ex + r * 0.16, ey + r * 0.14], 200, 340, fill=OUTLINE, width=lw)
        elif blink:
            d.line([(ex - r * 0.16, ey), (ex + r * 0.16, ey)], fill=OUTLINE, width=lw)
        else:
            d.ellipse([ex - r * 0.17, ey - r * eye_h, ex + r * 0.17, ey + r * eye_h], fill=(250, 250, 250), outline=OUTLINE, width=max(2, lw // 2))
            px, py = ex + gaze[0] * r * 0.08, ey + gaze[1] * r * 0.05
            pr = r * (0.07 if mood == "shock" else 0.09)
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(40, 26, 18))
            d.ellipse([px - pr * 0.3 + pr * 0.4, py - pr * 0.6, px + pr * 0.2 + pr * 0.4, py - pr * 0.1], fill=(255, 255, 255))
            if mood in ("angry", "cold"):  # Lid
                d.chord([ex - r * 0.19, ey - r * eye_h - 2, ex + r * 0.19, ey + r * eye_h * 0.6], 180, 360, fill=c["skin"])
                d.line([(ex - r * 0.18, ey - r * eye_h * 0.2), (ex + r * 0.18, ey - r * eye_h * 0.2)], fill=OUTLINE, width=max(2, lw // 2))
    # Nase
    d.line([(cx + r * 0.02, cy + r * 0.02), (cx - r * 0.07, cy + r * 0.25), (cx + r * 0.06, cy + r * 0.27)],
           fill=shade(c["skin"], 0.6), width=max(3, lw - 1))
    # Mund
    my = cy + r * 0.46
    if talk > 0.08:
        mw, mh = r * (0.2 + 0.08 * talk), r * 0.26 * talk
        d.ellipse([cx - mw, my - mh * 0.4, cx + mw, my + mh], fill=(90, 20, 30), outline=OUTLINE, width=max(2, lw // 2))
        d.rectangle([cx - mw * 0.7, my - mh * 0.3, cx + mw * 0.7, my - mh * 0.05], fill=(245, 245, 245))
    elif mood == "laugh":
        o = 0.6 + 0.4 * abs(math.sin(t * 11))
        d.chord([cx - r * 0.3, my - r * 0.18, cx + r * 0.3, my + r * 0.3 * o], 0, 180, fill=(90, 20, 30), outline=OUTLINE, width=max(2, lw // 2))
        d.rectangle([cx - r * 0.24, my + r * 0.02, cx + r * 0.24, my + r * 0.08], fill=(245, 245, 245))
    else:
        if mood in ("smirk", "nervous"):
            d.arc([cx - r * 0.25, my - r * 0.2, cx + r * 0.25, my + r * 0.1], 20, 120, fill=OUTLINE, width=lw)
        elif mood in ("angry", "sad", "cold"):
            d.arc([cx - r * 0.2, my, cx + r * 0.2, my + r * 0.2], 200, 340, fill=OUTLINE, width=lw)
        elif mood == "shock":
            d.ellipse([cx - r * 0.08, my - r * 0.02, cx + r * 0.08, my + r * 0.14], fill=(90, 20, 30), outline=OUTLINE, width=max(2, lw // 2))
        else:
            d.line([(cx - r * 0.18, my + r * 0.04), (cx + r * 0.18, my + r * 0.04)], fill=OUTLINE, width=lw)
    if tear:
        k = (t * 0.35) % 1
        tx, ty = cx - r * 0.38, ey + r * 0.15 + k * r * 0.5
        d.ellipse([tx - r * 0.05, ty - r * 0.05, tx + r * 0.05, ty + r * 0.09], fill=(150, 210, 255), outline=(60, 110, 160))
    if phone_ear:
        hx, hy = cx + r * 0.92, cy + r * 0.12
        ex_, ey_ = cx + r * 1.45, cy + r * 1.15
        d.line([(cx + sh * 0.8, cy + r * 2.2), (ex_, ey_)], fill=c["top"], width=int(r * 0.36))
        d.line([(ex_, ey_), (hx + r * 0.12, hy + r * 0.3)], fill=c["top"], width=int(r * 0.32))
        d.rounded_rectangle([hx - r * 0.06, hy - r * 0.5, hx + r * 0.2, hy + r * 0.28], 10, fill=(30, 30, 36), outline=(200, 205, 215), width=max(3, lw // 2))
        d.line([(hx - r * 0.04, hy - r * 0.4), (hx - r * 0.04, hy + r * 0.15)], fill=(150, 200, 240), width=max(3, lw // 2))
        d.ellipse([hx + r * 0.02, hy, hx + r * 0.38, hy + r * 0.36], fill=c["skin"], outline=OUTLINE, width=lw)
    # Arm mit Handy / Zeigefinger
    if phone:
        hx, hy = cx + r * 1.15, cy + r * 1.6
        d.line([(cx + sh * 0.8, cy + r * 2.6), (hx, hy)], fill=c["top"], width=int(r * 0.42))
        d.rounded_rectangle([hx - r * 0.22, hy - r * 0.75, hx + r * 0.22, hy + r * 0.05], 12, fill=(20, 20, 24), outline=OUTLINE, width=lw)
        d.rounded_rectangle([hx - r * 0.17, hy - r * 0.68, hx + r * 0.17, hy - r * 0.02], 8, fill=(170, 220, 255))
        d.ellipse([hx - r * 0.2, hy - r * 0.1, hx + r * 0.2, hy + r * 0.25], fill=c["skin"], outline=OUTLINE, width=lw)
    if card:  # Visitenkarte zwischen den Fingern
        hx, hy = cx + r * 1.15, cy + r * 1.5
        d.line([(cx + sh * 0.8, cy + r * 2.6), (hx, hy)], fill=c["top"], width=int(r * 0.42))
        d.rounded_rectangle([hx - r * 0.1, hy - r * 0.55, hx + r * 0.6, hy - r * 0.1], 6, fill=(20, 20, 24), outline=(200, 170, 90), width=max(3, lw // 2))
        d.line([(hx, hy - r * 0.38), (hx + r * 0.45, hy - r * 0.38)], fill=(200, 170, 90), width=max(3, lw // 2))
        d.ellipse([hx - r * 0.2, hy - r * 0.2, hx + r * 0.2, hy + r * 0.2], fill=c["skin"], outline=OUTLINE, width=lw)
    if duffel:  # Sporttasche in der Hand (links)
        hx, hy = cx - sh * 1.0, cy + r * 2.7
        d.line([(cx - sh * 0.85, cy + r * 1.5), (hx, hy - r * 0.2)], fill=c["top"], width=int(r * 0.4))
        d.rounded_rectangle([hx - r * 0.9, hy, hx + r * 0.5, hy + r * 0.75], int(r * 0.25), fill=(40, 40, 44), outline=OUTLINE, width=lw)
        d.line([(hx - r * 0.8, hy + r * 0.3), (hx + r * 0.4, hy + r * 0.3)], fill=(200, 60, 60), width=max(3, lw))
        d.ellipse([hx - r * 0.2, hy - r * 0.35, hx + r * 0.2, hy + r * 0.05], fill=c["skin"], outline=OUTLINE, width=lw)
    if gift:  # hält eine Goldkette hin
        hx, hy = cx + r * 1.2, cy + r * 1.35
        d.line([(cx + sh * 0.8, cy + r * 2.5), (hx, hy)], fill=c["top"], width=int(r * 0.42))
        d.arc([hx - r * 0.3, hy - r * 0.05, hx + r * 0.3, hy + r * 0.9], 0, 180, fill=(235, 190, 70), width=max(4, int(lw * 1.6)))
        d.line([(hx - r * 0.3, hy + r * 0.4), (hx - r * 0.05, hy)], fill=(235, 190, 70), width=max(4, int(lw * 1.6)))
        d.line([(hx + r * 0.3, hy + r * 0.4), (hx + r * 0.05, hy)], fill=(235, 190, 70), width=max(4, int(lw * 1.6)))
        d.ellipse([hx - r * 0.2, hy - r * 0.2, hx + r * 0.2, hy + r * 0.2], fill=c["skin"], outline=OUTLINE, width=lw)
    if rap:  # Hand geht im Takt (90 BPM)
        k = abs(math.sin(t * math.pi * 1.5))
        sx0, sy0 = cx + sh * 0.85, cy + r * 1.9
        ex0, ey0 = cx + r * 1.0, cy + r * (1.45 - 0.35 * k)
        d.line([(sx0, sy0), (ex0, ey0)], fill=c["top"], width=int(r * 0.42))
        d.ellipse([ex0 - r * 0.22, ey0 - r * 0.22, ex0 + r * 0.22, ey0 + r * 0.22], fill=c["skin"], outline=OUTLINE, width=lw)
        d.line([(ex0 - r * 0.05, ey0 - r * 0.15), (ex0 - r * 0.12, ey0 - r * 0.42)], fill=c["skin"], width=int(r * 0.11))
    if hand:  # Arm zum Handschlag ausgestreckt (hand = 1 rechts, -1 links)
        sx0, sy0 = cx + hand * sh * 0.85, cy + r * 1.6
        ex0, ey0 = sx0 + hand * r * 1.25, sy0 - r * 0.15
        d.line([(sx0, sy0), (ex0, ey0)], fill=c["top"], width=int(r * 0.42))
        d.ellipse([ex0 - r * 0.22, ey0 - r * 0.2, ex0 + r * 0.22, ey0 + r * 0.22], fill=c["skin"], outline=OUTLINE, width=lw)
    if point:
        ang = math.radians(-12 + 6 * math.sin(t * 9))
        sx0, sy0 = cx + sh * 0.85, cy + r * 1.5
        ex0, ey0 = sx0 + math.cos(ang) * r * 1.1, sy0 + math.sin(ang) * r * 1.1
        d.line([(sx0, sy0), (ex0, ey0)], fill=c["top"], width=int(r * 0.42))
        d.ellipse([ex0 - r * 0.2, ey0 - r * 0.2, ex0 + r * 0.2, ey0 + r * 0.2], fill=c["skin"], outline=OUTLINE, width=lw)
        d.line([(ex0, ey0), (ex0 + r * 0.45, ey0 - r * 0.05)], fill=c["skin"], width=int(r * 0.12))


# ---------------------------------------------------------------- Untertitel & Helfer
def caption(img, speaker, text):
    if not text:
        return
    d = ImageDraw.Draw(img)
    y = 1500
    f1, f2 = ImageFont.truetype(FONT_B, 42), ImageFont.truetype(FONT_B, 58)
    key = speaker.split()[0].capitalize() if speaker else ""
    col = CHARS.get(key, {}).get("name_color", (255, 255, 255))
    w = d.textlength(speaker.upper(), font=f1)
    d.text(((W - w) / 2, y), speaker.upper(), font=f1, fill=col, stroke_width=4, stroke_fill=(0, 0, 0))
    y += 60
    for line in textwrap.wrap(f"„{text}“", 26):
        w = d.textlength(line, font=f2)
        d.text(((W - w) / 2, y), line, font=f2, fill=(255, 255, 255), stroke_width=5, stroke_fill=(0, 0, 0))
        y += 70


def mouth(t, start, dur):
    """Mundöffnung 0..1 während der Sprechzeit, mit Silben-Rhythmus und kurzen Wortpausen."""
    if not (start <= t < start + dur - 0.1):
        return 0.0
    u = t - start
    syll = abs(math.sin(u * 2 * math.pi * 4.2))
    word = 0.25 if (u * 2.6) % 1 > 0.82 else 1.0
    return min(1.0, syll * word * 1.1)


def blinking(t, name):
    period = 2.6 + (hash(name) % 5) * 0.4
    return (t + hash(name) % 3) % period < 0.12


def say_dur(text):
    return max(1.0, len(text.split()) * 0.36 + 0.5)


# ---------------------------------------------------------------- Szene
def render(shots, out, bg_kind="night"):
    bg = background(bg_kind)
    total = sum(s["dur"] for s in shots)
    n = int(total * FPS)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i",
                             f"aevalsrc='0.05*sin(2*PI*55*t)*(0.6+0.4*sin(2*PI*0.2*t))+0.03*sin(2*PI*82.4*t)':s=44100:d={total:.2f}",
                             "-c:v", "libx264", "-crf", "22", "-preset", "medium", "-pix_fmt", "yuv420p",
                             "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    t0 = 0.0
    for shot in shots:
        frames = int(shot["dur"] * FPS)
        for f in range(frames):
            t = t0 + f / FPS
            lt = f / FPS
            frame = bg.copy()
            zoom = 1 + shot.get("push", 0.06) * lt / shot["dur"]
            d = ImageDraw.Draw(frame)
            if shot.get("table"):
                shisha_table(d, W / 2 + 120, 1330)
            for actor in shot["actors"]:
                name, x, y, r = actor["name"], actor["x"], actor["y"], actor["r"] * zoom
                speaking = shot.get("speaker") == name
                talk = mouth(lt, shot.get("line_start", 0.15), shot.get("line_dur", 0)) if speaking else 0
                draw_char(frame, name, W / 2 + (x - W / 2) * zoom, H / 2 + (y - H / 2) * zoom, r, t, talk=talk,
                          mood=actor.get("mood", "neutral"), gaze=actor.get("gaze", (0, 0)), blink=blinking(t, name),
                          phone=actor.get("phone", False), point=actor.get("point", False))
            if shot.get("shake"):
                dx, dy = int(8 * math.sin(t * 23)), int(6 * math.cos(t * 19))
                frame = frame.transform(frame.size, Image.AFFINE, (1, 0, dx, 0, 1, dy))
            caption(frame, shot.get("speaker", ""), shot.get("text", "") if lt >= shot.get("line_start", 0.15) - 0.05 else "")
            proc.stdin.write(frame.tobytes())
        t0 += shot["dur"]
    proc.stdin.close()
    proc.wait()
    print(f"→ {out} · {total:.1f} Sek.")


def line_shot(speaker, text, actors, **kw):
    ld = say_dur(text)
    return dict(speaker=speaker, text=text, line_start=0.15, line_dur=ld, dur=ld + 0.45, actors=actors, **kw)


def demo():
    sami_close = lambda mood, phone=True: [dict(name="Sami", x=W / 2, y=820, r=270, mood=mood, gaze=(-1, 0), phone=phone)]
    mert_close = lambda mood: [dict(name="Mert", x=W / 2, y=820, r=270, mood=mood, gaze=(1, 0))]
    shots = [
        line_shot("Mert", "Was machst du mit meinem Handy?!",
                  [dict(name="Mert", x=300, y=820, r=150, mood="angry", gaze=(1, 0.5), point=True),
                   dict(name="Sami", x=790, y=1020, r=140, mood="cold", gaze=(-1, -0.5), phone=True)],
                  table=True, shake=True, push=0.05),
        dict(dur=0.9, actors=sami_close("cold"), push=0.08),
        line_shot("Sami", "Nein, Bruder. Die Frage ist… warum schreibt MEIN Bruder dir um zwei Uhr nachts?",
                  sami_close("cold"), push=0.1),
        dict(dur=1.0, actors=mert_close("shock"), push=0.12),
        line_shot("Karim", "Sami. Leg das weg.", [dict(name="Karim", x=W / 2, y=820, r=270, mood="angry", gaze=(-1, 0))], push=0.08),
        line_shot("Sami", "Ah. JETZT redest du.", sami_close("smirk"), push=0.06),
        dict(dur=1.2, actors=[dict(name="Karim", x=W / 2, y=820, r=290, mood="sad", gaze=(0, 1))], push=0.1),
    ]
    out = ROOT / "folgen" / "cartoon_test_szene5.mp4"
    out.parent.mkdir(exist_ok=True)
    render(shots, out)


if __name__ == "__main__":
    {"demo": demo}[sys.argv[1] if len(sys.argv) > 1 else "demo"]()
