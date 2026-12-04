#!/usr/bin/env python3
"""Baut aus teil-XX/drehbuch.md ein 9:16-Animatic (Storyboard-Video mit Timing).

Kostenlos und offline: Pro Szene eine Titelkarte (Ort, Licht, Kamera), dann jede Zeile
als großer Untertitel mit farbigem Sprechernamen und Regie-Tag. Die Länge pro Zeile ist
an die Sprechdauer angelehnt. Das Animatic dient als Timing-Vorlage für CapCut, bevor
die echten Clips da sind.

  python3 produktion/animatic.py teil-01
"""
import re
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H = 1080, 1920
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SPEAKER_COLORS = {
    "SELIN": (255, 196, 92), "KARIM": (120, 190, 255), "MELIS": (255, 140, 190),
    "DRAGAN": (170, 255, 170), "CENGIZ": (230, 230, 230),
}
# Hintergrund-Verlauf (oben, unten) pro Szene: grob die Lichtstimmung aus dem Drehbuch
MOODS = {
    "teil-01": [((120, 70, 20), (20, 10, 5)), ((140, 60, 15), (25, 10, 5)), ((90, 55, 25), (15, 10, 5)),
                ((20, 35, 60), (0, 0, 5)), ((90, 20, 70), (10, 10, 40)), ((25, 45, 90), (5, 8, 25)),
                ((110, 10, 15), (0, 0, 0))],
    "teil-02": [((60, 35, 10), (5, 5, 15)), ((40, 30, 20), (0, 0, 0)), ((30, 40, 60), (0, 0, 0)),
                ((70, 80, 95), (5, 5, 10)), ((60, 60, 70), (5, 5, 5)), ((10, 60, 30), (0, 0, 0)),
                ((60, 60, 40), (0, 0, 0))],
}

STRIP = re.compile(r"[\U0001F000-\U0001FFFF☀-➿️]")


def clean(s):
    return STRIP.sub("", s).replace("*", "").strip()


def parse(md):
    hook = re.search(r"\*\*Hook-Text[^*]*\*\*\s*\*„(.+?)“\*", md)
    cliff = re.search(r"„(Teil \d+ folgt…)“", md)
    scenes = []
    for block in re.split(r"^### ", md, flags=re.M)[1:]:
        m = re.match(r"SZENE (\d+) – (.+?) \(", block)
        if not m:
            continue
        ort = re.search(r"\*\*Ort/Licht:\*\*\s*(.+)", block)
        kam = re.search(r"\*\*Kamera/Aktion:\*\*\s*(.+)", block)
        lines = []
        for ln in block.splitlines():
            d = re.match(r"- \*\*(.+?):\*\*\s*(?:\[(.+?)\])?\s*„(.+)“\s*$", ln)
            if d:
                lines.append((clean(d.group(1)), clean(d.group(2) or ""), clean(d.group(3))))
            elif re.match(r"- \*\((.+)\)\*", ln):
                lines.append(("", "", clean(re.match(r"- \*\((.+)\)\*", ln).group(1))))
        scenes.append({"nr": m.group(1), "title": clean(m.group(2)), "ort": clean(ort.group(1)) if ort else "",
                       "kamera": clean(kam.group(1)) if kam else "", "lines": lines})
    return (clean(hook.group(1)) if hook else ""), (cliff.group(1) if cliff else ""), scenes


def canvas(top, bottom):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)))
    return img, d


def block(d, text, y, size, color=(255, 255, 255), bold=False, width=22, gap=1.25):
    f = ImageFont.truetype(FONT_B if bold else FONT, size)
    for line in textwrap.wrap(text, width):
        w = d.textlength(line, font=f)
        d.text(((W - w) / 2, y), line, font=f, fill=color, stroke_width=3 if size > 50 else 0, stroke_fill=(0, 0, 0))
        y += int(size * gap)
    return y


def dur(text):
    return round(max(1.3, len(text.split()) * 0.3 + 0.5), 2)


def build(teil):
    md = (ROOT / teil / "drehbuch.md").read_text(encoding="utf-8")
    hook, cliff, scenes = parse(md)
    tmp = ROOT / "output" / teil / "animatic_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    frames = []

    def save(img, seconds):
        p = tmp / f"{len(frames):03d}.png"
        img.save(p)
        frames.append((p, seconds))

    moods = MOODS.get(teil, MOODS["teil-01"])
    title = re.search(r"^# .*?„(.+?)“ – (.+?)$", md, flags=re.M)
    if hook:
        img, d = canvas(*moods[0])
        y = block(d, "2:14 UHR", 560, 110, bold=True, width=12)
        y = block(d, clean(title.group(2)).replace(": Drehbuch", "") if title else teil, y + 10, 46, (220, 220, 220), width=30)
        block(d, f"„{hook}“", y + 120, 56, bold=True, width=24)
        save(img, dur(hook) + 0.5)

    for i, sc in enumerate(scenes):
        mood = moods[i % len(moods)]
        img, d = canvas(*mood)
        y = block(d, f"SZENE {sc['nr']}", 520, 50, (200, 200, 200), bold=True)
        y = block(d, sc["title"], y + 10, 80, bold=True, width=16)
        y = block(d, sc["ort"], y + 70, 38, (230, 230, 230), width=38)
        block(d, "Kamera: " + sc["kamera"], y + 40, 34, (180, 180, 180), width=42)
        save(img, 1.4)
        for speaker, tag, text in sc["lines"]:
            img, d = canvas(*mood)
            if speaker:
                key = speaker.split()[0].upper()
                y = block(d, speaker, 1080, 46, SPEAKER_COLORS.get(key, (255, 255, 255)), bold=True, width=36)
                if tag:
                    y = block(d, f"[{tag}]", y, 32, (190, 190, 190), width=46)
                block(d, f"„{text}“", y + 20, 62, bold=True, width=24)
                save(img, dur(text))
            else:
                block(d, f"( {text} )", 900, 46, (200, 200, 200), width=30)
                save(img, 1.2)

    if cliff:
        img, d = canvas((0, 0, 0), (0, 0, 0))
        block(d, cliff, 900, 80, bold=True, width=18)
        save(img, 1.8)

    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p}'\nduration {s}\n" for p, s in frames) + f"file '{frames[-1][0]}'\n")
    out = ROOT / "output" / teil / f"{teil}_animatic.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-movflags", "+faststart", str(out)], check=True)
    total = sum(s for _, s in frames)
    print(f"{out.relative_to(ROOT)} · {len(frames)} Karten · {total:.0f} Sek.")


if __name__ == "__main__":
    for t in sys.argv[1:] or ["teil-01"]:
        build(t)
