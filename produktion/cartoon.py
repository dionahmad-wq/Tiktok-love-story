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
                 top=(34, 32, 36), inner=(236, 228, 210), inner_style="hoodie", chain=False,
                 name_color=(255, 200, 90)),
    "Mert": dict(skin=(222, 172, 132), hair=(52, 36, 26), hair_style="sidepart", beard=None,
                 top=(201, 176, 136), inner=(245, 245, 245), inner_style="tee", chain=False,
                 name_color=(255, 140, 195)),
    "Karim": dict(skin=(188, 132, 92), hair=(18, 16, 16), hair_style="fade", beard="full",
                  top=(22, 22, 26), inner=(22, 22, 26), inner_style="track", chain=True,
                  name_color=(110, 185, 255)),
    "Dragan": dict(skin=(205, 160, 125), hair=(30, 26, 24), hair_style="buzz", beard="stubble",
                   top=(26, 28, 30), inner=(110, 110, 116), inner_style="hoodie", chain=False,
                   name_color=(150, 240, 150)),
}


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


# ---------------------------------------------------------------- Hintergrund
def background(kind, seed=1):
    """dusk = goldene Stunde, night = Neon-Nacht, rooftop = Parkhausdach, empty = leere Terrasse, dark = Handy-Dunkel."""
    rnd = random.Random(seed)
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
              phone_ear=False, tear=False):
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
    if name == "Sami" or name == "Mert":  # Revers (Lederjacke / Trenchcoat)
        lap = shade(c["top"], 0.8)
        for sx in (-1, 1):
            d.polygon([(cx + sx * r * 0.45, cy + r * 1.0), (cx + sx * r * 0.95, cy + r * 1.3), (cx + sx * r * 0.4, cy + r * 2.2)],
                      fill=lap, outline=OUTLINE)
    if c["chain"]:
        d.arc([cx - r * 0.55, cy + r * 0.7, cx + r * 0.55, cy + r * 1.75], 20, 160, fill=(215, 220, 230), width=int(lw * 1.6))
    # Hals
    d.rectangle([cx - r * 0.3, cy + r * 0.6, cx + r * 0.3, cy + r * 1.05], fill=shade(c["skin"], 0.85))
    # Ohren
    for sx in (-1, 1):
        d.ellipse([cx + sx * r * 0.82 - r * 0.14, cy - r * 0.15, cx + sx * r * 0.82 + r * 0.14, cy + r * 0.25],
                  fill=c["skin"], outline=OUTLINE, width=lw)
    # Kopf
    d.ellipse([cx - r * 0.82, cy - r, cx + r * 0.82, cy + r * 0.95], fill=c["skin"], outline=OUTLINE, width=lw)
    # Bart
    if c["beard"]:
        col = shade(c["skin"], 0.72) if c["beard"] == "stubble" else c["hair"]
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
        d.line([(x1, y1), (x2, y2)], fill=hc if st != "buzz" else shade(c["hair"], 1.0), width=int(r * 0.1))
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
    col = CHARS.get(speaker.split()[0], {}).get("name_color", (255, 255, 255))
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
