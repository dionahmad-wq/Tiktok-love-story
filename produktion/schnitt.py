#!/usr/bin/env python3
"""Baut aus Szenenbildern eine fertige 9:16-Folge: Kamerafahrten (Zoom/Pan), Untertitel
mit Sprechernamen, Display-Insert, Hook, Cliffhanger-Karte und Spannungs-Soundteppich.
Wenn output/<teil>/audio/<datei>.mp3 existiert (ElevenLabs), wird die Stimme eingesetzt
und die Clip-Länge an die Sprachdauer angepasst.

  python3 produktion/schnitt.py teil-01 serie/bilder-teil-01-v1
"""
import json
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
COLORS = {"SELIN": (255, 200, 90), "KARIM": (110, 185, 255), "MELIS": (255, 140, 195),
          "DRAGAN": (150, 240, 150), "CENGIZ": (235, 235, 235)}

# Clip-Plan Teil 1: (Bild-ID, Bewegung, [(Sprecher, Text, Audiodatei)], Extras)
PLAN = {
    "teil-01": {
        "hook": "Ich hab die Sprachnachricht von meinem Freund auf dem Handy meiner besten Freundin gefunden…",
        "ende": "Teil 2 folgt…",
        "clips": [
            ("1A", "in", [("MELIS", "Wallah, der Typ schreibt mir schon wieder, so anstrengend…", "S1A_Melis_01.mp3")], {}),
            ("1B", "in", [("SELIN", "Welcher Typ?", "S1B_Selin_01.mp3"),
                           ("MELIS", "Egal. Kennst du nicht.", "S1B_Melis_01.mp3")], {}),
            ("2A", "left", [("KARIM", "Na, Prinzessin? Vermisst?", "S2A_Karim_01.mp3"),
                             ("SELIN", "Kommt drauf an, wo du warst.", "S2A_Selin_01.mp3")], {}),
            ("2B", "in", [("KARIM", "Bei Dragan. Frag ihn.", "S2B_Karim_01.mp3"),
                           ("", "", None),
                           ("DRAGAN", "…Ja. Bei mir.", "S2B_Dragan_01.mp3")], {}),
            ("3", "in", [("MELIS", "Bin kurz Toilette.", "S3_Melis_01.mp3"),
                          ("SELIN (denkt)", "Warum hat sie meinen Freund… mit Herz gespeichert?", "S3_Selin_01.mp3")],
             {"notification": "Karim ♥  ·  Sprachnachricht  ·  02:14"}),
            ("4A", "slow", [("KARIM (Sprachnachricht)", "Sag ihr nix. Noch nicht. Ich regel das.", "S4A_Karim_Sprachnachricht.mp3")], {}),
            ("4B", "right", [("", "", None)], {"min": 2.2}),
            ("5A", "shake", [("MELIS", "Was machst du mit meinem Handy?!", "S5A_Melis_01.mp3"),
                              ("SELIN", "Nein, Schatz. Die Frage ist… was macht MEIN Freund auf deinem Handy?", "S5A_Selin_01.mp3")], {}),
            ("5B", "shake", [("KARIM", "Selin. Leg das weg.", "S5B_Karim_01.mp3"),
                              ("SELIN", "Ah. JETZT redest du.", "S5B_Selin_01.mp3")], {}),
            ("6A", "in", [("KARIM", "Es ist nicht so, wie du denkst!", "S6A_Karim_01.mp3"),
                           ("SELIN", "Dann sag mir, wie es ist. Jetzt.", "S6A_Selin_01.mp3")], {}),
            ("6B", "face", [("", "", None),
                             ("KARIM", "…Ich kann nicht.", "S6B_Karim_01.mp3"),
                             ("SELIN", "Dann kannst du mich auch nicht.", "S6B_Selin_01.mp3")], {"fallback": "6A"}),
            ("7A", "in", [("DRAGAN", "Sie hat die Sprachnachricht gehört.", "S7A_Dragan_01.mp3")], {}),
            ("7B", "slow", [("DRAGAN", "Nein, Bruder… Wenn sie rausfindet, dass es um ihren Vater geht… ist alles vorbei.", "S7B_Dragan_01.mp3")], {}),
        ],
    },
}


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


def say_time(text):
    return max(1.2, len(text.split()) * 0.36 + 0.6) if text else 1.3


def draw_center(d, text, y, size, fill, bold=True, width=24, stroke=5):
    f = ImageFont.truetype(FONT_B if bold else FONT, size)
    for line in textwrap.wrap(text, width):
        w = d.textlength(line, font=f)
        d.text(((W - w) / 2, y), line, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))
        y += int(size * 1.22)
    return y


def caption_png(path, speaker, text, hook=None, notification=None):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if hook:
        draw_center(d, hook, 230, 54, (255, 255, 255), width=26)
    if notification:
        box = (90, 170, W - 90, 330)
        d.rounded_rectangle(box, 36, fill=(30, 30, 34, 225))
        f = ImageFont.truetype(FONT_B, 40)
        d.text((140, 200), "Nachrichten", font=ImageFont.truetype(FONT, 30), fill=(190, 190, 190))
        d.text((140, 245), notification, font=f, fill=(255, 255, 255))
    if text:
        key = speaker.split()[0].upper()
        y = draw_center(d, speaker, 1330, 40, COLORS.get(key, (255, 255, 255)), width=40, stroke=4)
        draw_center(d, f"„{text}“", y + 8, 60, (255, 255, 255), width=24)
    img.save(path)


def motion_filter(kind, frames):
    z = {"in": "1+0.10*on/{n}", "slow": "1+0.05*on/{n}", "shake": "1.08+0.02*on/{n}",
         "left": "1.10", "right": "1.10", "face": "1.25+0.12*on/{n}"}[kind].format(n=frames)
    x = {"left": "(iw-iw/zoom)*(1-on/{n})", "right": "(iw-iw/zoom)*on/{n}",
         "shake": "(iw-iw/zoom)/2+12*sin(on*1.7)", "face": "(iw-iw/zoom)*0.62"}.get(kind, "(iw-iw/zoom)/2").format(n=frames)
    y = {"shake": "(ih-ih/zoom)/2+10*cos(on*2.3)", "face": "(ih-ih/zoom)*0.22"}.get(kind, "(ih-ih/zoom)/2")
    return (f"scale={W * 2}:{H * 2},zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={W}x{H}:fps={FPS},"
            f"vignette=PI/4.5,noise=alls=4:allf=t,format=yuv420p")


def build(teil, img_dir):
    plan = PLAN[teil]
    img_dir = ROOT / img_dir
    work = ROOT / "output" / teil / "schnitt"
    work.mkdir(parents=True, exist_ok=True)
    audio_dir = ROOT / "output" / teil / "audio"
    parts, has_voice = [], False

    for i, (cid, kind, lines, extra) in enumerate(plan["clips"]):
        img = img_dir / f"{cid}.jpg"
        if not img.exists() and extra.get("fallback"):
            img = img_dir / f"{extra['fallback']}.jpg"
        if not img.exists():
            print(f"{cid}: Bild fehlt, übersprungen")
            continue
        # Zeitplan der Zeilen
        timeline, t = [], 0.25
        for spk, text, afile in lines:
            a = audio_dir / afile if afile else None
            dur = probe(a) + 0.35 if a and a.exists() else say_time(text)
            has_voice |= bool(a and a.exists())
            timeline.append((t, dur, spk, text, a if a and a.exists() else None))
            t += dur
        total = max(t + 0.35, extra.get("min", 0))
        frames = int(total * FPS)

        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(img)]
        overlays = []
        for j, (start, dur, spk, text, _) in enumerate(timeline):
            hook = plan["hook"] if i == 0 else None
            if not text and not hook and not extra.get("notification"):
                continue
            png = work / f"{cid}_{j}.png"
            caption_png(png, spk, text, hook=hook if j == 0 else None, notification=extra.get("notification"))
            cmd += ["-i", str(png)]
            end = start + dur if j < len(timeline) - 1 else total
            overlays.append((len(overlays) + 1, start if j else 0, end))
        audio_inputs = [(start, a) for start, _, _, _, a in timeline if a]
        for _, a in audio_inputs:
            cmd += ["-i", str(a)]

        fc = f"[0:v]{motion_filter(kind, frames)}[v0]"
        last = "v0"
        for k, (idx, s, e) in enumerate(overlays):
            fc += f";[{last}][{idx}:v]overlay=enable='between(t,{s:.2f},{e:.2f})'[v{k + 1}]"
            last = f"v{k + 1}"
        n_img = 1 + len(overlays)
        amix = []
        for k, (start, _) in enumerate(audio_inputs):
            ms = int(start * 1000)
            extra_fx = ",highpass=f=300,lowpass=f=3400" if "Sprachnachricht" in str(_) else ""
            fc += f";[{n_img + k}:a]adelay={ms}|{ms}{extra_fx}[a{k}]"
            amix.append(f"[a{k}]")
        fc += f";anullsrc=r=44100:cl=stereo,atrim=0:{total:.2f}[sil]"
        fc += f";[sil]{''.join(amix)}amix=inputs={1 + len(amix)}:normalize=0[aout]"
        out = work / f"{i:02d}_{cid}.mp4"
        cmd += ["-filter_complex", fc, "-map", f"[{last}]", "-map", "[aout]", "-t", f"{total:.2f}",
                "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-ar", "44100", str(out)]
        subprocess.run(cmd, check=True)
        parts.append(out)
        print(f"{cid}: {total:.1f}s")

    # Endkarte
    end_png = work / "ende.png"
    img = Image.new("RGB", (W, H), (0, 0, 0))
    draw_center(ImageDraw.Draw(img), plan["ende"], 880, 86, (255, 255, 255), width=18)
    img.save(end_png)
    end = work / "99_ende.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(end_png), "-f", "lavfi", "-i",
                    "anullsrc=r=44100:cl=stereo", "-t", "2", "-r", str(FPS), "-vf", "format=yuv420p",
                    "-c:v", "libx264", "-c:a", "aac", str(end)], check=True)
    parts.append(end)

    lst = work / "liste.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    joined = work / "joined.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c", "copy", str(joined)], check=True)
    total = probe(joined)
    # Spannungs-Soundteppich: tiefer Drone + Herzschlag, Bass-Hit auf den Schnitt zur Endkarte
    hit = max(0, total - 2.0)
    drone = (f"aevalsrc='0.05*sin(2*PI*55*t)*(0.6+0.4*sin(2*PI*0.15*t))+0.035*sin(2*PI*82.4*t)"
             f"+0.25*exp(-25*mod(t,1.1))*sin(2*PI*48*t)*gt(t,{hit - 14:.2f})*lt(t,{hit:.2f})"
             f"+0.6*exp(-3*(t-{hit:.2f}))*sin(2*PI*38*t)*gte(t,{hit:.2f})':s=44100:d={total:.2f}")
    final = ROOT / "output" / teil / f"{teil}_folge.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-f", "lavfi", "-i", drone,
                    "-filter_complex", "[1:a]volume=0.9,afade=t=in:d=1.5[d];[0:a][d]amix=inputs=2:normalize=0[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-crf", "23", "-maxrate", "5M", "-bufsize", "10M", "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", str(final)], check=True)
    print(f"→ {final.relative_to(ROOT)} · {total:.0f} Sek. · Stimmen: {'ja' if has_voice else 'noch nicht'}")


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
