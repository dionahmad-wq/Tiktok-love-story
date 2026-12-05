#!/usr/bin/env python3
"""Baut eine komplette Cartoon-Folge mit Stimmen:
  1. Stimmen pro Zeile mit Piper (freie deutsche Stimmen, offline) + Stimm-Effekte
  2. Lippensynchronisation: Mundöffnung folgt der Lautstärke der Stimme, Bild für Bild
  3. Zeichnen aller Szenen (Figuren, Hintergründe, Kamera, Untertitel)
  4. Sounddesign: Spannungs-Drone, Handy-Vibration, Nachrichten-Ping, Herzschlag, Bass-Hit
  5. Mischen und Export als 9:16-MP4

  python3 produktion/folge_cartoon.py teil-01          # „2:14 Uhr“ Teil 1 (Piper-Stimmen)
  python3 produktion/folge_cartoon.py 16bars-teil-01   # „16 BARS“ Teil 1 (ElevenLabs-Stimmen, Cache in serie-2/audio/)
"""
import hashlib
import json
import math
import re
import subprocess
import sys
import tarfile
import urllib.request
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import cartoon as C  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FPS, SR = C.FPS, 44100
W, H = C.W, C.H
VOICE_DIR = ROOT / "produktion" / "voices"
VOICE_URL = "https://github.com/rhasspy/piper/releases/download/v0.0.2/voice-de-{v}-low.tar.gz"

# Stimme pro Figur: Piper-Modell, Tonhöhe (1.0 = normal), Sprechtempo (>1 = langsamer)
VOICES = {
    "Sami": ("thorsten", 1.00, 1.00),
    "Karim": ("karlsson", 0.93, 0.95),
    "Mert": ("pavoque", 1.07, 0.90),
    "Dragan": ("thorsten", 0.84, 1.18),
}


# ---------------------------------------------------------------- Stimmen
def ensure_voice(v):
    model = VOICE_DIR / v / f"de-{v}-low.onnx"
    if not model.exists():
        (VOICE_DIR / v).mkdir(parents=True, exist_ok=True)
        tmp = VOICE_DIR / f"{v}.tar.gz"
        urllib.request.urlretrieve(VOICE_URL.format(v=v), tmp)
        with tarfile.open(tmp) as tf:
            tf.extractall(VOICE_DIR / v)
        tmp.unlink()
    return model


def tts_text(text):
    text = re.sub(r"\b([A-ZÄÖÜ]{2,})\b", lambda m: m.group(1).capitalize(), text)  # MEIN → Mein
    return text.replace("…", ", ").replace("?!", "!")


FX = {
    None: "",
    "shout": ",volume=1.25",
    "quiet": ",volume=0.75",
    "phone": ",highpass=f=350,lowpass=f=3200,volume=1.3",
    "thought": ",aecho=0.8:0.6:60|120:0.35|0.2,volume=0.85",
    "whisper": ",volume=0.8,lowpass=f=6000",
}


def make_line(work, idx, speaker, text, fx):
    model_name, pitch, length = VOICES[speaker]
    model = ensure_voice(model_name)
    raw = work / f"line{idx:02d}_raw.wav"
    out = work / f"line{idx:02d}.wav"
    subprocess.run([sys.executable, "-m", "piper", "-m", str(model), "-f", str(raw),
                    "--length-scale", str(length), "--noise-scale", "0.7", "--noise-w-scale", "0.9"],
                   input=tts_text(text), text=True, check=True, capture_output=True)
    with wave.open(str(raw)) as w:
        sr = w.getframerate()
    filt = (f"asetrate={int(sr * pitch)},aresample={SR},atempo={1 / pitch:.4f},"
            f"silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
            f"silenceremove=start_periods=1:start_threshold=-45dB,areverse{FX[fx]}")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", filt, "-ac", "1", "-ar", str(SR), str(out)],
                   check=True)
    return load_wav(out)


def make_line_elevenlabs(work, cache, idx, speaker, text, fx, tag, voices, tempo=1.0):
    """Zeile über ElevenLabs (eleven_v3 mit Emotions-Tag). Jede Zeile wird nur einmal erzeugt:
    der Dateiname hängt an Stimme, Tag und Text, Änderungen am Drehbuch erzeugen nur die geänderten Zeilen neu."""
    import stimmen
    spoken = f"[{tag}] {text}" if tag else text
    key = hashlib.sha1(f"{voices[speaker]}|{spoken}".encode()).hexdigest()[:10]
    mp3 = cache / f"{speaker}_{key}.mp3"
    if not mp3.exists():
        cache.mkdir(parents=True, exist_ok=True)
        mp3.write_bytes(stimmen.tts(voices[speaker], spoken, speaker, "eleven_v3"))
        print(f"   ElevenLabs → {mp3.name}", flush=True)
    out = work / f"line{idx:02d}.wav"
    # Stille vorn/hinten weg, lange Pausen in der Zeile auf 0.35 s kürzen
    filt = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,"
            f"areverse,silenceremove=stop_periods=-1:stop_duration=0.6:stop_threshold=-45dB:stop_silence=0.35{FX[fx]}"
            + (f",atempo={tempo}" if tempo != 1.0 else ""))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-af", filt, "-ac", "1", "-ar", str(SR), str(out)],
                   check=True)
    return load_wav(out)


def load_wav(path):
    with wave.open(str(path)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    peak = np.max(np.abs(a)) or 1
    return a / peak * 0.85


def envelope(audio):
    """Mundöffnung pro Videobild aus der Lautstärke (0..1)."""
    hop = SR // FPS
    n = len(audio) // hop + 1
    rms = np.array([np.sqrt(np.mean(audio[i * hop:(i + 1) * hop] ** 2) + 1e-9) for i in range(n)])
    ref = np.percentile(rms, 90) or 1
    env = np.clip((rms / ref) ** 0.8, 0, 1)
    env[env < 0.12] = 0
    # leicht glätten, damit der Mund nicht flackert
    return np.convolve(env, [0.25, 0.5, 0.25], mode="same")


# ---------------------------------------------------------------- Soundeffekte
def sfx_buzz(dur=1.0):
    t = np.arange(int(SR * dur)) / SR
    gate = ((t % 0.5) < 0.3).astype(np.float32)
    return 0.22 * np.sign(np.sin(2 * np.pi * 160 * t)) * gate * np.exp(-0.3 * t)


def sfx_ping():
    t = np.arange(int(SR * 0.6)) / SR
    return 0.25 * (np.sin(2 * np.pi * 1320 * t) + 0.5 * np.sin(2 * np.pi * 1980 * t)) * np.exp(-7 * t)


def sfx_heartbeat(dur):
    t = np.arange(int(SR * dur)) / SR
    out = np.zeros_like(t)
    for beat in np.arange(0, dur, 0.95):
        for off, amp in ((0, 0.55), (0.22, 0.35)):
            u = t - beat - off
            m = u >= 0
            out[m] += amp * np.sin(2 * np.pi * 52 * u[m]) * np.exp(-22 * u[m])
    return out


def sfx_hit():
    t = np.arange(int(SR * 2.5)) / SR
    return 0.8 * np.sin(2 * np.pi * 40 * t * (1 - 0.15 * t)) * np.exp(-2.2 * t) + 0.15 * np.random.default_rng(1).normal(size=len(t)) * np.exp(-25 * t)


def beat_track(dur, bpm=90):
    """Dunkler Boom-Bap-Beat: Kick, Snare, Hi-Hats, Sub-Bass in Moll."""
    rng = np.random.default_rng(7)
    t = np.arange(int(SR * dur)) / SR
    out = np.zeros_like(t)
    step = 60 / bpm / 2  # Achtel
    bass_notes = [55.0, 55.0, 65.4, 49.0]
    for i, at in enumerate(np.arange(0, dur, step)):
        pos = i % 16
        u = t - at
        m = (u >= 0) & (u < 0.6)
        if pos in (0, 5, 8, 11):  # Kick
            out[m] += 0.9 * np.sin(2 * np.pi * (48 + 90 * np.exp(-30 * u[m])) * u[m]) * np.exp(-9 * u[m])
        if pos in (4, 12):  # Snare
            n = rng.normal(size=m.sum())
            out[m] += (0.35 * n + 0.25 * np.sin(2 * np.pi * 190 * u[m])) * np.exp(-16 * u[m])
        m2 = (u >= 0) & (u < 0.05)  # Hi-Hat
        out[m2] += 0.08 * rng.normal(size=m2.sum()) * np.exp(-90 * u[m2])
        if pos % 4 == 0:  # Sub-Bass
            f = bass_notes[(i // 8) % 4]
            m3 = (u >= 0) & (u < step * 4)
            out[m3] += 0.25 * np.sin(2 * np.pi * f * u[m3]) * np.exp(-1.5 * u[m3])
    return 0.3 * out


def beatbox_track(path, dur, work):
    """Beatbox-Loop (nur Mundgeräusche, keine Instrumente) auf die ganze Folge verlängert."""
    wav = work / "beatbox.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), str(wav)], check=True)
    loop = load_wav(wav)
    reps = int(dur * SR / len(loop)) + 1
    return 0.42 * np.tile(loop, reps)[:int(dur * SR)]


def load_sfx(path, work, af=None):
    """Geräusch-Datei (mp3) → Mono-Array, optional mit ffmpeg-Filter (z. B. Tiefpass für Innenräume)."""
    wav = work / (Path(path).stem + ("_inn" if af else "") + ".wav")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(path)] + (["-af", af] if af else []) + ["-ac", "1", "-ar", str(SR), str(wav)]
    subprocess.run(cmd, check=True)
    return load_wav(wav)


def sfx_car(dur=2.0):
    t = np.arange(int(SR * dur)) / SR
    env = np.sin(np.pi * t / dur) ** 2
    noise = np.convolve(np.random.default_rng(3).normal(size=len(t)), np.ones(200) / 200, mode="same")
    return env * (0.5 * noise * 6 + 0.12 * np.sin(2 * np.pi * 38 * t))


def sfx_whoosh(dur=0.6):
    t = np.arange(int(SR * dur)) / SR
    noise = np.random.default_rng(5).normal(size=len(t))
    return 0.25 * np.convolve(noise, np.ones(30) / 30, mode="same") * np.sin(np.pi * t / dur) ** 2


def drone(dur, intensity):
    t = np.arange(int(SR * dur)) / SR
    return intensity * (0.06 * np.sin(2 * np.pi * 55 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.17 * t))
                        + 0.04 * np.sin(2 * np.pi * 82.4 * t) + 0.02 * np.sin(2 * np.pi * 110.3 * t + np.sin(t)))


# ---------------------------------------------------------------- Spezial-Bilder
def phone_closeup(frame, lt, notify):
    d = ImageDraw.Draw(frame)
    d.rectangle([0, 0, W, H], fill=(58, 36, 26))
    for y in range(0, H, 90):
        d.line([(0, y), (W, y + 40)], fill=(70, 44, 32), width=6)
    shake = int(6 * math.sin(lt * 70)) if lt < 1.2 else 0
    x0, y0 = 260 + shake, 420
    d.rounded_rectangle([x0, y0, x0 + 560, y0 + 1080], 70, fill=(16, 16, 20), outline=C.OUTLINE, width=10)
    lit = lt > 0.3
    d.rounded_rectangle([x0 + 30, y0 + 40, x0 + 530, y0 + 1040], 50, fill=(150, 200, 240) if lit else (24, 24, 30))
    if lit:
        d.text((x0 + 150, y0 + 120), notify[2] if len(notify) > 2 else "02:14", font=ImageFont.truetype(C.FONT_B, 110), fill=(255, 255, 255))
        d.rounded_rectangle([x0 + 50, y0 + 330, x0 + 510, y0 + 520], 30, fill=(245, 245, 248))
        d.text((x0 + 80, y0 + 350), notify[0], font=ImageFont.truetype(C.FONT_B, 48), fill=(20, 20, 24))
        d.text((x0 + 80, y0 + 420), notify[1], font=ImageFont.truetype(C.FONT_B, 34), fill=(90, 90, 100))
        d.ellipse([x0 + 420, y0 + 360, x0 + 480, y0 + 420], fill=(230, 40, 60))


def card_closeup(frame, lt, bg):
    """Großaufnahme Visitenkarte vor unscharfem Hintergrund."""
    from PIL import ImageFilter
    frame.paste(bg.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(frame)
    k = min(1.0, lt / 0.35)
    y0 = int(1900 - k * 1180)
    x0 = 150
    d.ellipse([x0 + 520, y0 + 330, x0 + 760, y0 + 560], fill=(214, 168, 130), outline=C.OUTLINE, width=8)  # Daumen
    d.rounded_rectangle([x0, y0, x0 + 780, y0 + 460], 26, fill=(14, 14, 18), outline=(200, 170, 90), width=8)
    d.text((x0 + 60, y0 + 70), "VITO", font=ImageFont.truetype(C.FONT_B, 120), fill=(230, 200, 120))
    d.line([(x0 + 60, y0 + 230), (x0 + 720, y0 + 230)], fill=(200, 170, 90), width=5)
    d.text((x0 + 60, y0 + 260), "NACHTWERK RECORDS", font=ImageFont.truetype(C.FONT_B, 54), fill=(240, 240, 240))
    d.text((x0 + 60, y0 + 345), "Studio Elf", font=ImageFont.truetype(C.FONT_B, 44), fill=(160, 160, 170))
    d.ellipse([x0 + 560, y0 + 380, x0 + 760, y0 + 560], fill=(214, 168, 130), outline=C.OUTLINE, width=8)


def time_card(frame, lt, dur, bg, title, sub=None):
    """Zeitsprung-Einblendung: dunkler, unscharfer Hintergrund der nächsten Szene + großer Text, ein- und ausgeblendet."""
    from PIL import ImageFilter
    frame.paste(Image.blend(bg.filter(ImageFilter.GaussianBlur(22)), Image.new("RGB", (W, H)), 0.62))
    a = min(1.0, lt / 0.3, max(0.0, (dur - lt) / 0.3))
    d = ImageDraw.Draw(frame)
    f1 = ImageFont.truetype(C.FONT_B, 92)
    col = tuple(int(255 * a) for _ in range(3))
    y = 840
    for line in title.split("\n"):
        w = d.textlength(line, font=f1)
        d.text(((W - w) / 2, y), line, font=f1, fill=col, stroke_width=6, stroke_fill=(0, 0, 0))
        y += 112
    lw = int(360 * min(1.0, lt / 0.6))
    d.line([(W / 2 - lw, y + 14), (W / 2 + lw, y + 14)], fill=(int(255 * a), int(60 * a), int(80 * a)), width=6)
    if sub:
        f2 = ImageFont.truetype(C.FONT_B, 50)
        w = d.textlength(sub, font=f2)
        d.text(((W - w) / 2, y + 50), sub, font=f2, fill=tuple(int(190 * a) for _ in range(3)), stroke_width=4, stroke_fill=(0, 0, 0))


def hook_box(frame, text, y=250, size=84, col=(255, 255, 255), box=(200, 20, 40)):
    """Großer, kurzer Hook-Text in einer Box (in einer Sekunde lesbar)."""
    import textwrap
    d = ImageDraw.Draw(frame)
    f = ImageFont.truetype(C.FONT_B, size)
    lines = textwrap.wrap(text, 16)
    lh = int(size * 1.15)
    wmax = max(d.textlength(ln, font=f) for ln in lines)
    d.rounded_rectangle([W / 2 - wmax / 2 - 34, y - 18, W / 2 + wmax / 2 + 34, y + lh * len(lines) + 14], 26, fill=box)
    for i, ln in enumerate(lines):
        w = d.textlength(ln, font=f)
        d.text(((W - w) / 2, y + i * lh), ln, font=f, fill=col, stroke_width=4, stroke_fill=(0, 0, 0))


def badge(frame, text):
    """Countdown-Schild oben rechts, die ganze Folge über sichtbar."""
    d = ImageDraw.Draw(frame)
    f = ImageFont.truetype(C.FONT_B, 44)
    w = d.textlength(text, font=f)
    d.rounded_rectangle([W - w - 90, 70, W - 40, 150], 22, fill=(200, 20, 40), outline=(255, 255, 255), width=4)
    d.text((W - w - 65, 86), text, font=f, fill=(255, 255, 255))


def time_banner(frame, lt, title, sub):
    """Zeitsprung als Banner über der laufenden Szene (statt schwarzer Tafel)."""
    if lt > 1.8:
        return
    k = min(1.0, lt / 0.18)
    x = int(-700 + k * 740)
    d = ImageDraw.Draw(frame)
    t = title.replace("\n", " ")
    f1, f2 = ImageFont.truetype(C.FONT_B, 64), ImageFont.truetype(C.FONT_B, 40)
    w = max(d.textlength(t, font=f1), d.textlength(sub or "", font=f2)) + 60
    d.rectangle([x, 1200, x + w, 1200 + (150 if sub else 100)], fill=(12, 12, 18))
    d.rectangle([x, 1200, x + 12, 1200 + (150 if sub else 100)], fill=(255, 50, 80))
    d.text((x + 34, 1212), t, font=f1, fill=(255, 255, 255))
    if sub:
        d.text((x + 34, 1290), sub, font=f2, fill=(200, 200, 210))


def follow_button(frame, lt, y=820, scale=1.0):
    d = ImageDraw.Draw(frame)
    pulse = (1 + 0.07 * math.sin(lt * 7)) * scale
    bw, bh = 420 * pulse, 120 * pulse
    d.rounded_rectangle([W / 2 - bw / 2, y - bh / 2, W / 2 + bw / 2, y + bh / 2], int(bh / 2), fill=(254, 44, 85),
                        outline=(255, 255, 255), width=6)
    f = ImageFont.truetype(C.FONT_B, int(62 * pulse))
    w = d.textlength("+ FOLGEN", font=f)
    d.text((W / 2 - w / 2, y - 38 * pulse), "+ FOLGEN", font=f, fill=(255, 255, 255))


def end_card_cta(ende, cta, lt, t):
    """Endkarte mit Call to Action: „Teil X folgt…“, Folgen-Button, sprechende Figur unten."""
    frame = Image.new("RGB", (W, H), (8, 8, 12))
    top_text(frame, ende, y=420, size=86)
    top_text(frame, cta["text"], y=600, size=52)
    d = ImageDraw.Draw(frame)
    pulse = 1 + 0.06 * math.sin(lt * 7)
    bw, bh = 420 * pulse, 120 * pulse
    d.rounded_rectangle([W / 2 - bw / 2, 820 - bh / 2, W / 2 + bw / 2, 820 + bh / 2], int(bh / 2), fill=(254, 44, 85))
    f = ImageFont.truetype(C.FONT_B, int(62 * pulse))
    w = d.textlength("+ FOLGEN", font=f)
    d.text((W / 2 - w / 2, 820 - 38 * pulse), "+ FOLGEN", font=f, fill=(255, 255, 255))
    if cta.get("line"):
        spk = cta["line"][0]
        idx = int((lt - 0.6) * FPS)
        talk = float(cta["env"][idx]) if 0 <= idx < len(cta["env"]) else 0.0
        C.draw_char(frame, spk, W / 2, 1170, 190, t, talk=talk, mood="smirk", gaze=(0, 0), blink=C.blinking(t, spk))
        if lt >= 0.55:
            C.caption(frame, spk, cta["line"][1])
    return frame


def wobble(frame, t, strength):
    """Nervöse Handkamera für Spannung: leichtes Drehen + Verschieben, etwas reingezoomt (keine schwarzen Ecken)."""
    a = math.radians(strength * (0.9 * math.sin(t * 5.3) + 0.5 * math.sin(t * 11.7 + 1)))
    dx = strength * (14 * math.sin(t * 6.1) + 6 * math.sin(t * 17.3))
    dy = strength * (10 * math.cos(t * 5.7) + 5 * math.sin(t * 13.9 + 2))
    sc = 1 + 0.035 * strength
    ca, sa = math.cos(a) / sc, math.sin(a) / sc
    cx, cy = W / 2, H / 2
    # inverse Abbildung Ausgabe → Eingabe (Drehung um die Bildmitte, Zoom, Versatz)
    coeffs = (ca, -sa, cx - ca * cx + sa * cy + dx, sa, ca, cy - sa * cx - ca * cy + dy)
    return frame.transform(frame.size, Image.AFFINE, coeffs, resample=Image.BILINEAR)


def light_sweep(frame, k):
    """Autoscheinwerfer streichen über die Szene."""
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x = -500 + k * 2200
    d.polygon([(x - 120, 0), (x + 220, 0), (x + 520, H), (x - 420, H)], fill=(255, 245, 210, 70))
    frame.paste(Image.alpha_composite(frame.convert("RGBA"), layer).convert("RGB"))


def flicker(frame, t):
    """Neonröhre im Treppenhaus flackert."""
    if (t * 7.3) % 5 < 0.35:
        frame.paste(Image.blend(frame, Image.new("RGB", frame.size, (0, 0, 0)), 0.45))


def smoke(frame, t, cx, cy, r):
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(7):
        k = ((t * 0.25) + i / 7) % 1
        x = cx + r * 1.1 + math.sin(k * 6 + i) * r * 0.35 + k * r * 0.6
        y = cy - r * 0.6 - k * r * 2.6
        rr = r * (0.12 + k * 0.45)
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(230, 200, 210, int(60 * (1 - k))))
    frame.paste(Image.alpha_composite(frame.convert("RGBA"), layer).convert("RGB"))


def top_text(frame, text, y=200, size=52):
    d = ImageDraw.Draw(frame)
    f = ImageFont.truetype(C.FONT_B, size)
    import textwrap
    for line in textwrap.wrap(text, 28):
        w = d.textlength(line, font=f)
        d.text(((W - w) / 2, y), line, font=f, fill=(255, 255, 255), stroke_width=5, stroke_fill=(0, 0, 0))
        y += int(size * 1.25)


# ---------------------------------------------------------------- Folge
def A(name, x, y, r, **kw):
    return dict(name=name, x=x, y=y, r=r, **kw)


def CLOSE(name, **kw):
    return A(name, W / 2, 820, 270, **kw)


def teil01():
    T = "dusk"
    N = "night"
    return dict(
        hook="Mein Bruder schickt meinem besten Freund um 2:14 nachts eine Sprachnachricht…",
        hook_shots=2,
        ende="Teil 2 folgt…",
        shots=[
            # SZENE 1
            dict(bg=T, table=True, sfx=[(0.0, "buzz")], push=0.04,
                 line=("Mert", "Wallah, der Typ schreibt mir schon wieder, so anstrengend…", None), pre=0.6,
                 actors=[A("Mert", 320, 1000, 140, mood="nervous", gaze=(1, 0), phone=True), A("Sami", 790, 1010, 140, gaze=(-1, 0))]),
            dict(bg=T, line=("Sami", "Welcher Typ?", "quiet"), actors=[CLOSE("Sami", mood="cold", gaze=(-1, 0))]),
            dict(bg=T, line=("Mert", "Egal. Kennst du nicht.", None), actors=[CLOSE("Mert", mood="nervous", gaze=(1, 0.6))]),
            # SZENE 2
            dict(bg=T, table=True, line=("Karim", "Na, Habibi? Vermisst?", None), pre=0.5,
                 actors=[A("Mert", 900, 1020, 115, gaze=(-1, 0), mood="nervous"), A("Sami", 600, 1010, 140, gaze=(-1, -0.5)),
                         A("Karim", -150, 790, 150, x_to=240, mood="smirk", gaze=(1, 0.3))]),
            dict(bg=T, line=("Sami", "Kommt drauf an, wo du warst.", None), actors=[CLOSE("Sami", mood="smirk", gaze=(-1, 0))]),
            dict(bg=T, line=("Karim", "Bei Dragan. Frag ihn.", None), actors=[CLOSE("Karim", mood="nervous", gaze=(1, 0))]),
            dict(bg=T, line=("Dragan", "…Ja. Bei mir.", "quiet"), pre=1.0, push=0.1, actors=[CLOSE("Dragan", mood="cold", gaze=(-1, 0))]),
            # SZENE 3
            dict(bg=T, table=True, line=("Mert", "Bin kurz Toilette.", None),
                 actors=[A("Sami", 600, 1010, 140, gaze=(1, 0)), A("Mert", 880, 960, 130, x_to=1350, gaze=(1, 0))]),
            dict(bg=None, dur=2.4, phone_closeup=("Karim", "Sprachnachricht · 02:14"), sfx=[(0.3, "ping"), (0.3, "buzz")]),
            dict(bg=T, line=("Sami", "Warum schreibt Karim ihm um zwei Uhr nachts?", "thought"), label="SAMI (denkt)",
                 push=0.12, actors=[CLOSE("Sami", mood="shock", gaze=(0, 1))]),
            # SZENE 4
            dict(bg="dark", line=("Karim", "Sag ihm nix. Noch nicht. Ich regel das.", "phone"), label="KARIM (Sprachnachricht)",
                 pre=0.6, post=1.0, sfx=[(0.0, "heart")], push=0.1, drone=0.5,
                 actors=[CLOSE("Sami", mood="shock", gaze=(0, 0), phone_ear=True)]),
            dict(bg=N, dur=2.2, push=0.05,
                 actors=[A("Karim", 380, 900, 170, mood="laugh"), A("Dragan", 740, 930, 160, mood="smirk", gaze=(-1, 0))]),
            # SZENE 5
            dict(bg=N, table=True, shake=True, line=("Mert", "Was machst du mit meinem Handy?!", "shout"),
                 actors=[A("Mert", 300, 820, 150, mood="angry", gaze=(1, 0.5), point=True),
                         A("Sami", 790, 1020, 140, mood="cold", gaze=(-1, -0.5), phone=True)]),
            dict(bg=N, pre=0.9, push=0.1, line=("Sami", "Nein, Bruder. Die Frage ist… warum schreibt MEIN Bruder dir um zwei Uhr nachts?", None),
                 actors=[CLOSE("Sami", mood="cold", gaze=(-1, 0), phone=True)]),
            dict(bg=N, dur=1.1, push=0.14, actors=[CLOSE("Mert", mood="shock", gaze=(1, 0))]),
            dict(bg=N, line=("Karim", "Sami. Leg das weg.", "quiet"), actors=[CLOSE("Karim", mood="angry", gaze=(-1, 0))]),
            dict(bg=N, line=("Sami", "Ah. JETZT redest du.", None), actors=[CLOSE("Sami", mood="smirk", gaze=(-1, 0), phone=True)]),
            # SZENE 6
            dict(bg="rooftop", line=("Karim", "Es ist nicht so, wie du denkst!", "shout"), pre=0.4, drone=0.8,
                 actors=[A("Karim", 280, 760, 90, r_to=120, mood="sad", gaze=(1, 0.5)),
                         A("Sami", 600, 980, 170, r_to=240, y_to=900, mood="sad", tear=True, gaze=(0, 0.3))]),
            dict(bg="rooftop", line=("Sami", "Dann sag mir, wie es ist. Jetzt.", None),
                 actors=[CLOSE("Sami", mood="sad", tear=True, gaze=(1, 0))]),
            dict(bg="rooftop", pre=1.8, push=0.12, line=("Karim", "…Ich kann nicht.", "quiet"),
                 actors=[CLOSE("Karim", mood="sad", gaze=(0, 1))]),
            dict(bg="rooftop", pre=0.5, post=0.8, line=("Sami", "Dann sind wir keine Brüder mehr.", "quiet"),
                 actors=[CLOSE("Sami", mood="cold", tear=True, gaze=(1, 0))]),
            dict(bg="rooftop", dur=2.2, actors=[A("Karim", 260, 900, 150, mood="sad", gaze=(1, 1)),
                                                A("Sami", 650, 940, 150, x_to=1350, mood="cold", gaze=(1, 0))]),
            # SZENE 7
            dict(bg="empty", smoke=True, pre=0.8, drone=1.4, sfx=[(0.0, "heart")],
                 line=("Dragan", "Er hat die Sprachnachricht gehört.", "whisper"),
                 actors=[A("Dragan", 540, 980, 160, mood="cold", phone_ear=True, gaze=(-1, 0))]),
            dict(bg="empty", smoke=True, pre=1.0, post=0.6, push=0.14, drone=1.6,
                 line=("Dragan", "Nein, Bruder… Wenn er rausfindet, dass es um seinen Vater geht… ist alles vorbei.", "whisper"),
                 actors=[CLOSE("Dragan", mood="cold", phone_ear=True, gaze=(-1, 0))]),
        ],
    )


def teil01_16bars():
    """„16 BARS“ Teil 1 – Das Angebot."""
    B, ST, BR, SW, P = "block", "studio", "backroom", "stairs", "rooftop"
    return dict(
        tts="elevenlabs", voices=ROOT / "serie-2" / "stimmen.json", cache=ROOT / "serie-2" / "audio" / "teil-01",
        out="16bars-teil-01_cartoon.mp4",
        beatbox=ROOT / "serie-2" / "audio" / "beatbox_90bpm.mp3",  # Beat nur aus Mundgeräuschen, keine Instrumente
        # Keine Töne/Instrumente: Stadt + Wind statt Drone, Windböe statt Herzschlag, Autotür statt Bass-Hit
        ambience=ROOT / "serie-2" / "audio" / "stadt_nacht.mp3", indoor=("studio", "backroom", "stairs"),
        sfx_files={"heart": ROOT / "serie-2" / "audio" / "windboe.mp3", "car": ROOT / "serie-2" / "audio" / "auto_kommt.mp3",
                   "hit": ROOT / "serie-2" / "audio" / "autotuer.mp3"},
        hook="Ein Fremder bietet mir 50.000 für eine Unterschrift. Meine Crew sagt nein. Mein Boss sagt ja.",
        hook_shots=2,
        ende="Teil 2 folgt…",
        shots=[
            # SZENE 1 – Hof, Mo rappt
            dict(bg=B, beat=1.0, pre=1.4, push=0.05, label="MO ♪", tag="rapping, rhythmic",
                 line=("Mo", "Grauer Beton, doch mein Kopf ist in Farbe – kein Cent auf dem Konto, nur Hunger und Narben.", None),
                 actors=[A("Tarek", 230, 1020, 130, mood="smirk", gaze=(1, 0)), A("Mo", 540, 940, 150, rap=True, mood="cold"),
                         A("Jonas", 860, 1030, 125, phone=True, gaze=(-1, 0))]),
            dict(bg=B, beat=1.0, push=0.12, label="MO ♪", tag="rapping, intense",
                 line=("Mo", "Sie reden von Ehre, doch keiner hält Wort – ich nehm' meine Jungs mit, sonst geh' ich nicht fort.", None),
                 actors=[CLOSE("Mo", rap=True, mood="angry", gaze=(0, 0))]),
            dict(bg=B, beat=0.6, tag="laughs, excited", line=("Tarek", "Bruder, das ist Feuer! Lad das hoch, jetzt!", "shout"),
                 actors=[CLOSE("Tarek", mood="laugh", point=True)]),
            dict(bg=B, beat=0.4, tag="grinning", line=("Jonas", "Schon drin. Zwölftausend Views. In einer Stunde.", None),
                 actors=[CLOSE("Jonas", mood="smirk", phone=True, gaze=(-1, 0))]),
            # SZENE 2 – Vito taucht auf
            dict(bg=B, dur=1.7, time=("AM NÄCHSTEN\nABEND", 'Hof, Block 16'), sfx=[(0.0, "whoosh")]),
            dict(bg=B, dur=1.8, sweep=True, sfx=[(0.0, "car")], push=0.03, drone=1.3,
                 actors=[A("Tarek", 230, 1020, 130, mood="cold", gaze=(-1, 0)), A("Mo", 540, 950, 150, mood="shock", gaze=(-1, 0)),
                         A("Jonas", 860, 1030, 125, mood="nervous", gaze=(-1, 0))]),
            dict(bg=B, tag="smooth, friendly", line=("Vito", "Mo, richtig? Ich hab dein Video gesehen.", None), pre=0.6,
                 actors=[A("Vito", -150, 880, 150, x_to=260, mood="smirk", gaze=(1, 0.3)),
                         A("Mo", 690, 990, 140, gaze=(-1, -0.4)), A("Jonas", 950, 1040, 115, gaze=(-1, 0), mood="nervous")]),
            dict(bg=B, shake=True, tag="aggressive", line=("Tarek", "Und wer bist du? Wir kennen dich nicht.", "shout"),
                 actors=[CLOSE("Tarek", mood="angry", point=True, gaze=(-1, 0))]),
            dict(bg=B, tag="amused, calm", line=("Vito", "Noch nicht.", "quiet"), pre=0.6, post=0.3,
                 actors=[CLOSE("Vito", mood="smirk", gaze=(1, 0))]),
            dict(bg=B, dur=1.9, card_closeup=True, sfx=[(0.0, "whoosh")]),
            dict(bg=B, tag="smooth", line=("Vito", "Morgen. Studio Elf. Fünfzigtausend auf den Tisch.", None),
                 actors=[CLOSE("Vito", mood="smirk", card=True, gaze=(1, 0))]),
            dict(bg=B, dur=1.8, push=0.16, drone=1.5, sfx=[(0.0, "heart")], actors=[CLOSE("Mo", mood="shock", gaze=(0, 0))]),
            dict(bg=B, tag="whispers, shocked", line=("Jonas", "…Fünfzig?", "whisper"), post=0.6, push=0.1,
                 actors=[CLOSE("Jonas", mood="shock", gaze=(-1, 0))]),
            # SZENE 3 – Hakans Hinterzimmer
            dict(bg=BR, dur=1.7, time=("EINE STUNDE\nSPÄTER", 'Hakans Hinterzimmer'), sfx=[(0.0, "whoosh")]),
            dict(bg=BR, tea=True, tag="angry", line=("Tarek", "Hakan, sag ihm, dass der Typ ein Fake ist.", None), pre=0.5,
                 actors=[A("Tarek", 280, 880, 150, mood="angry", point=True, gaze=(1, 0.3)),
                         A("Hakan", 760, 960, 160, mood="cold", gaze=(-1, 0))]),
            dict(bg=BR, tag="calm, deep", line=("Hakan", "Geh hin. Hör dir an, was er will.", "quiet"), pre=0.8, push=0.08,
                 actors=[CLOSE("Hakan", mood="neutral", gaze=(-1, 0))]),
            dict(bg=BR, shake=True, tag="shouting", line=("Tarek", "Seit wann schicken wir unsere Jungs zu Fremden?!", "shout"),
                 actors=[CLOSE("Tarek", mood="angry", point=True, gaze=(1, 0))]),
            dict(bg=BR, tag="cold, quiet", line=("Hakan", "Seit ich es sage.", "quiet"), pre=1.1, post=0.8, push=0.12, drone=1.4,
                 actors=[CLOSE("Hakan", mood="cold", gaze=(1, 0))]),
            dict(bg=BR, dur=1.3, push=0.1, actors=[CLOSE("Mo", mood="sad", gaze=(1, 0))]),
            dict(bg=BR, dur=1.4, push=0.1, drone=1.3, actors=[CLOSE("Hakan", mood="sad", gaze=(1, 1))]),
            # SZENE 4 – Studio Elf
            dict(bg=ST, dur=1.7, time=("AM NÄCHSTEN\nTAG", 'Studio Elf'), sfx=[(0.0, "whoosh")]),
            dict(bg=ST, desk=True, tag="smooth", line=("Vito", "Fünfzigtausend. Studio, Video, alles.", None), pre=0.5,
                 actors=[A("Vito", 280, 860, 150, mood="smirk", gaze=(1, 0)), A("Mo", 690, 930, 145, gaze=(-1, 0)),
                         A("Jonas", 940, 980, 115, gaze=(-1, 0))]),
            dict(bg=ST, tag="suspicious", line=("Mo", "Und wo ist der Haken?", None), actors=[CLOSE("Mo", mood="cold", gaze=(-1, 0))]),
            dict(bg=ST, tag="smirking", line=("Vito", "Kein Haken. Nur du. Ohne die Jungs aus dem Block.", None),
                 actors=[CLOSE("Vito", mood="smirk", gaze=(1, 0))]),
            dict(bg=ST, dur=1.3, push=0.1, actors=[CLOSE("Jonas", mood="sad", gaze=(1, 0))]),
            dict(bg=ST, tag="firm", line=("Mo", "Ich geh nirgendwo hin ohne meine Jungs.", None), pre=0.4,
                 actors=[CLOSE("Mo", mood="angry", gaze=(-1, 0))]),
            dict(bg=ST, tag="cold, threatening", line=("Vito", "Freitag. Unterschreib … oder jemand anders bezahlt dafür.", "quiet"),
                 pre=0.8, post=0.8, push=0.14, drone=1.5, actors=[CLOSE("Vito", mood="cold", gaze=(1, 0))]),
            # SZENE 5 – Treppenhaus
            dict(bg=SW, dur=1.7, time=("AM SELBEN\nABEND", 'Treppenhaus'), sfx=[(0.0, "whoosh")]),
            dict(bg=SW, flicker=True, tag="whispers", line=("Tarek", "Hör zu. Hakan hat Schulden. Bei Leuten, die man nicht warten lässt.", "whisper"),
                 pre=0.5, drone=1.3,
                 actors=[A("Tarek", 360, 870, 155, mood="nervous", gaze=(1, 0)), A("Mo", 730, 950, 145, gaze=(-1, 0))]),
            dict(bg=SW, flicker=True, tag="confused", line=("Mo", "Was hat das mit mir zu tun?", None),
                 actors=[CLOSE("Mo", mood="nervous", gaze=(-1, 0))]),
            dict(bg=SW, flicker=True, tag="serious, low", line=("Tarek", "Frag dich mal, warum er so schnell ja gesagt hat.", "quiet"),
                 post=0.7, push=0.14, drone=1.4, actors=[CLOSE("Tarek", mood="cold", gaze=(1, 0))]),
            # SZENE 6 – Parkdeck: Handschlag
            dict(bg=P, dur=1.7, time=("ZWEI TAGE\nSPÄTER", 'Donnerstag, 23:40 Uhr'), sfx=[(0.0, "whoosh")]),
            dict(bg=P, dur=2.2, car=(700, 1060, 0.5), drone=1.4, sfx=[(0.0, "heart")],
                 actors=[A("Vito", 590, 905, 60, mood="smirk", gaze=(1, 0)), A("Hakan", 810, 905, 62, gaze=(-1, 0)),
                         A("Mo", -120, 1060, 200, x_to=230, mood="shock", gaze=(1, -0.3))]),
            dict(bg=P, car=(540, 1330, 1.0), tag="satisfied", line=("Vito", "Freitag unterschreibt er.", "quiet"), pre=0.6, drone=1.4,
                 actors=[A("Vito", 330, 880, 150, mood="smirk", hand=1, gaze=(1, 0)),
                         A("Hakan", 760, 880, 155, mood="cold", hand=-1, gaze=(-1, 0))]),
            dict(bg=P, tag="low, tired", line=("Hakan", "…Dann sind wir quitt.", "quiet"), pre=1.0, post=0.6, push=0.12, drone=1.6,
                 actors=[CLOSE("Hakan", mood="sad", gaze=(0, 1))]),
            dict(bg=P, dur=2.2, push=0.2, drone=1.8, sfx=[(0.0, "heart")], actors=[CLOSE("Mo", mood="shock", tear=True, gaze=(0, 0))]),
        ],
    )


def teil02_16bars():
    """„16 BARS“ Teil 2 – Freitag. Max. 1:10 inkl. Endkarte mit Call to Action. (So gepostet – nicht mehr ändern.)"""
    B, ST, BR = "block", "studio", "backroom"
    return dict(
        tts="elevenlabs", voices=ROOT / "serie-2" / "stimmen.json", cache=ROOT / "serie-2" / "audio" / "teil-02",
        out="16bars-teil-02_cartoon.mp4",
        beatbox=ROOT / "serie-2" / "audio" / "beatbox_90bpm.mp3",
        ambience=ROOT / "serie-2" / "audio" / "stadt_nacht.mp3", indoor=("studio", "backroom", "stairs"),
        sfx_files={"heart": ROOT / "serie-2" / "audio" / "windboe.mp3", "hit": ROOT / "serie-2" / "audio" / "autotuer.mp3"},
        pre=0.15, post=0.25, tempo={"Vito": 1.12},
        hook="Ich hab gesehen, wie mein Boss mich verkauft. Heute ist Freitag.",
        hook_shots=2,
        ende="Teil 3 folgt…",
        cta=dict(text="Folge, damit du's nicht verpasst", line=("Mo", "Folg uns, wenn du wissen willst, wie's ausgeht.", "whispers")),
        shots=[
            # SZENE 1 – Studio, Jonas liest den Vertrag
            dict(bg=ST, desk=True, beat=0.5, tag="nervous, reading", line=("Jonas", "Bruder… hier steht: Vorschuss geht direkt an Dritte.", None),
                 pre=0.5, actors=[A("Mo", 330, 900, 150, mood="cold", gaze=(1, 0.3)), A("Jonas", 740, 920, 145, mood="nervous", gaze=(0, 1))]),
            dict(bg=ST, beat=0.4, tag="cold", line=("Mo", "An wen?", "quiet"), actors=[CLOSE("Mo", mood="cold", gaze=(1, 0))]),
            dict(bg=ST, beat=0.3, tag="quiet, worried", line=("Jonas", "Steht nicht drin. Und alle deine Songs gehören denen. Für immer.", "quiet"),
                 push=0.1, actors=[CLOSE("Jonas", mood="sad", gaze=(-1, 0))]),
            dict(bg=ST, dur=1.0, push=0.14, drone=1.4, actors=[CLOSE("Mo", mood="angry", gaze=(0, 0))]),
            # SZENE 2 – Hinterzimmer, Mo stellt Hakan
            dict(bg=BR, tea=True, tag="angry, hurt", line=("Mo", "Ich hab euch gesehen. Dich und Vito. Im Parkhaus.", None), pre=0.4,
                 actors=[A("Mo", 290, 880, 150, mood="angry", point=True, gaze=(1, 0.3)), A("Hakan", 760, 960, 160, mood="cold", gaze=(-1, 0))]),
            dict(bg=BR, tag="calm, deep", line=("Hakan", "…Dann weißt du ja Bescheid.", "quiet"), pre=0.7, push=0.08,
                 actors=[CLOSE("Hakan", mood="cold", gaze=(-1, 0))]),
            dict(bg=BR, shake=True, tag="shouting, hurt", line=("Mo", "Du verkaufst mich?!", "shout"),
                 actors=[CLOSE("Mo", mood="angry", tear=True, gaze=(1, 0))]),
            dict(bg=BR, tag="cold, quiet", line=("Hakan", "Ich hab dich großgezogen. Jetzt bist du mal dran.", "quiet"), pre=0.6, post=0.6,
                 push=0.12, drone=1.5, actors=[CLOSE("Hakan", mood="cold", gaze=(1, 0))]),
            # SZENE 3 – Hof, Tarek will los
            dict(bg=B, tag="furious", line=("Tarek", "Ich fahr jetzt zu diesem Vito. Allein.", "shout"), pre=0.3,
                 actors=[A("Tarek", 330, 880, 155, mood="angry", gaze=(1, 0)), A("Mo", 740, 940, 150, mood="sad", gaze=(-1, 0))]),
            dict(bg=B, tag="firm", line=("Mo", "Bleib hier. Ich regel das.", None), actors=[CLOSE("Mo", mood="cold", gaze=(-1, 0))]),
            dict(bg=B, tag="hesitant, nervous", line=("Tarek", "…Mo. Du weißt nicht alles.", "quiet"), pre=0.6, post=0.5, push=0.12, drone=1.4,
                 actors=[CLOSE("Tarek", mood="nervous", gaze=(0, 1))]),
            # SZENE 4 – Studio Elf, 23:40
            dict(bg=ST, dur=1.4, time=("FREITAG\n23:40 UHR", "Studio Elf"), sfx=[(0.0, "whoosh")]),
            dict(bg=ST, desk=True, tag="smirking", line=("Vito", "Na? Stift dabei?", None),
                 actors=[A("Vito", 300, 860, 150, mood="smirk", gaze=(1, 0)), A("Mo", 730, 930, 150, mood="angry", gaze=(-1, 0))]),
            dict(bg=ST, tag="threatening, low", line=("Mo", "Ich unterschreib gar nix. Nicht für Hakans Schulden.", None),
                 actors=[CLOSE("Mo", mood="angry", gaze=(-1, 0))]),
            dict(bg=ST, tag="laughs softly, cold", line=("Vito", "Hakan? Der ist nur der Bote.", None), pre=0.4,
                 actors=[CLOSE("Vito", mood="smirk", gaze=(1, 0))]),
            dict(bg=ST, tag="whispers, threatening", line=("Vito", "Frag mal deinen Cousin, wessen Schulden das sind.", "whisper"),
                 pre=0.4, push=0.14, drone=1.6, actors=[CLOSE("Vito", mood="cold", gaze=(1, 0))]),
            dict(bg=ST, dur=1.3, push=0.18, drone=1.7, sfx=[(0.0, "heart")], actors=[CLOSE("Mo", mood="shock", gaze=(0, 0))]),
            dict(bg=B, dur=1.4, push=0.12, drone=1.7, actors=[CLOSE("Tarek", mood="sad", gaze=(1, 1))]),
        ],
    )


def teil03_16bars():
    """„16 BARS“ Teil 3 – Letzte Strophe (Finale). Max. 1:10, Call to Action.
    Ab hier: Mo mit Stimme „Lucius“, keine Spannungsgeräusche – Spannung = Kamera wackelt."""
    B, ST, BR = "block", "studio", "backroom"
    voices = json.loads((ROOT / "serie-2" / "stimmen.json").read_text())
    return dict(
        tts="elevenlabs", voices=ROOT / "serie-2" / "stimmen.json", cache=ROOT / "serie-2" / "audio" / "teil-03",
        voice_override={"Mo": voices["Mo_ab_teil3"]},
        out="16bars-teil-03_cartoon.mp4",
        beatbox=ROOT / "serie-2" / "audio" / "beatbox_90bpm.mp3",
        sfx=False, tension_wobble=True,
        pre=0.15, post=0.25, tempo={"Vito": 1.12},
        hook="Mein Cousin wusste es die ganze Zeit.",
        hook_shots=2,
        ende="Staffel 2 folgt…",
        cta=dict(text="Folge, damit du Staffel 2 nicht verpasst", line=("Mo", "Folg uns. Das war erst der Anfang.", "low, serious")),
        shots=[
            # SZENE 1 – Hof, Nacht: Tarek gesteht
            dict(bg=B, tag="cold", line=("Mo", "Wessen Schulden, Tarek?", None), pre=0.4,
                 actors=[A("Mo", 330, 880, 155, mood="cold", gaze=(1, 0)), A("Tarek", 750, 950, 150, mood="sad", gaze=(-1, 1))]),
            dict(bg=B, tag="ashamed, voice breaking", line=("Tarek", "Meine. Ich hab's verzockt. Alles.", "quiet"), pre=0.7, drone=1.5,
                 actors=[CLOSE("Tarek", mood="sad", tear=True, gaze=(0, 1))]),
            dict(bg=B, tag="desperate", line=("Tarek", "Hakan hat's auf sich genommen. Für mich.", None),
                 actors=[CLOSE("Tarek", mood="nervous", gaze=(-1, 0))]),
            dict(bg=B, tag="hurt, quiet", line=("Mo", "Und bezahlen sollte ich.", "quiet"), pre=0.5, post=0.6, drone=1.6, push=0.14,
                 actors=[CLOSE("Mo", mood="sad", gaze=(-1, 0))]),
            # SZENE 2 – Hinterzimmer: Hakan
            dict(bg=BR, tea=True, tag="tired, deep", line=("Hakan", "Ich wollte ihn schützen. Dich hätte ich danach rausgeholt.", "quiet"),
                 pre=0.5, actors=[A("Hakan", 300, 900, 160, mood="sad", gaze=(1, 0.5)), A("Mo", 760, 920, 155, mood="cold", gaze=(-1, 0))]),
            dict(bg=BR, tag="cold, angry", line=("Mo", "Loyalität, Hakan? Ihr habt mich verkauft. Alle beide.", None), drone=1.5,
                 actors=[CLOSE("Mo", mood="angry", gaze=(-1, 0))]),
            dict(bg=BR, dur=1.2, push=0.1, actors=[CLOSE("Hakan", mood="sad", gaze=(1, 1))]),
            # SZENE 3 – Studio, 2 Uhr nachts: Mo rappt die Wahrheit
            dict(bg=ST, dur=1.3, time=("2 UHR\nNACHTS", "Studio")),
            dict(bg=ST, desk=True, tag="serious", line=("Jonas", "Was machst du?", "quiet"),
                 actors=[A("Jonas", 300, 880, 150, mood="nervous", gaze=(1, 0)), A("Mo", 740, 900, 155, mood="cold", gaze=(-1, 0))]),
            dict(bg=ST, tag="determined", line=("Mo", "Ich unterschreib nicht. Ich erzähl's.", None),
                 actors=[CLOSE("Mo", mood="cold", gaze=(0, 0))]),
            dict(bg=ST, beat=1.0, pre=0.9, label="MO ♪", tag="rapping, intense",
                 line=("Mo", "Sie nannten es Ehre, doch es war nur 'ne Rechnung – Bruder gegen Bruder, und ich war die Zahlung.", None),
                 actors=[CLOSE("Mo", rap=True, mood="angry", gaze=(0, 0))]),
            dict(bg=ST, beat=1.0, push=0.12, label="MO ♪", tag="rapping, powerful",
                 line=("Mo", "Kein Vertrag, kein Label, kein Preis für mein' Namen – ich hab' alles verloren, doch mich selbst nicht verraten.", None),
                 actors=[A("Jonas", 250, 960, 120, mood="smirk", gaze=(1, 0)), A("Mo", 620, 880, 165, rap=True, mood="cold")]),
            # SZENE 4 – drei Tage später: der Song explodiert, Hakan kommt mit der Kette
            dict(bg=B, dur=1.3, time=("DREI TAGE\nSPÄTER", "Hof, Block 16")),
            dict(bg=B, tag="amazed", line=("Jonas", "Eine Million Views. In drei Tagen.", None),
                 actors=[CLOSE("Jonas", mood="smirk", phone=True, gaze=(1, 0))]),
            dict(bg=B, tag="quiet, respectful", line=("Hakan", "Die gehört jetzt dir.", "quiet"), pre=0.6,
                 actors=[A("Hakan", 330, 870, 160, mood="sad", gift=True, gaze=(1, 0)), A("Mo", 790, 920, 155, mood="cold", gaze=(-1, 0))]),
            dict(bg=B, tag="cold, firm", line=("Mo", "Ich will keine Kette. Ich will meine Jungs zurück.", None), pre=0.4, post=0.5,
                 actors=[CLOSE("Mo", mood="cold", gaze=(-1, 0))]),
            # SZENE 5 – Cliffhanger: Vito ruft Jonas an
            dict(bg=B, label="VITO (Telefon)", tag="smooth, quiet", line=("Vito", "Jonas. Neues Angebot. Nur für dich.", "phone"), pre=0.5,
                 drone=1.5, actors=[CLOSE("Jonas", mood="shock", phone_ear=True, gaze=(1, 0))]),
            dict(bg=B, dur=1.0, push=0.1, actors=[A("Mo", 540, 950, 150, mood="smirk", gaze=(0, 0))]),
            dict(bg=B, tag="whispers", line=("Jonas", "…Ich hör zu.", "whisper"), pre=0.6, post=0.8, push=0.16, drone=1.7,
                 actors=[CLOSE("Jonas", mood="cold", phone_ear=True, gaze=(-1, 0))]),
        ],
    )


def staffel2_basis(folge, **kw):
    """Gemeinsame Einstellungen für 16 BARS Staffel 2: 1:00–1:15, sofort spannender Einstieg (Flash-Forward),
    Call to Action am Ende, keine Instrumente / Spannungsgeräusche (Kamera wackelt), Mo mit Stimme „Lucius“."""
    voices = json.loads((ROOT / "serie-2" / "stimmen.json").read_text())
    ep = dict(tts="elevenlabs", voices=ROOT / "serie-2" / "stimmen.json",
              cache=ROOT / "serie-2" / "audio" / f"s2-folge-{folge:02d}", voice_override={"Mo": voices["Mo_ab_teil3"]},
              out=f"16bars-s2-folge-{folge:02d}_cartoon.mp4", beatbox=ROOT / "serie-2" / "audio" / "beatbox_90bpm.mp3",
              sfx=False, tension_wobble=True, pre=0.15, post=0.3, tempo={"Vito": 1.18}, hook_shots=3,
              ende=f"Folge {folge + 1} folgt…",
              # Retention (Absprung bei Sek. 10): kein Leerlauf am Anfang, Zeittafeln als Banner, großer kurzer Hook,
              # zweiter Haken um Sek. 5–11, Countdown-Schild, Zoom-Ruck bei jedem Schnitt, etwas schneller sprechen
              fast_open=12, time_as_overlay=True, hook_big=True, punch=True, tempo_all=1.08)
    ep.update(kw)
    return ep


def s2_folge01():
    """Staffel 2 „7 TAGE“, Folge 1 – Noch 7 Tage."""
    B, SW, BR = "block", "stairs", "backroom"
    return staffel2_basis(
        1,
        hook="SEIN COUSIN IST WEG.",
        hook_shots=2, badge="NOCH 7 TAGE", loop_text=(4.5, 11.5, "Einer im Block ist der Verräter…"),
        ende="NOCH 6 TAGE…",
        cta=dict(text="Folge 2 kommt – folge, damit du sie nicht verpasst", line=("Mo", "Wer ist der Verräter? Schreib's in die Kommentare. Und folg uns.", "low, serious")),
        shots=[
            # COLD OPEN – Rashid stellt das Ultimatum
            dict(bg=B, sweep=True, tag="cold, calm", line=("Rashid", "Sieben Tage. Fünfzigtausend.", "quiet"), pre=0.5, drone=1.5,
                 actors=[CLOSE("Rashid", mood="cold", gaze=(1, 0))]),
            dict(bg=B, tag="threatening, quiet", line=("Rashid", "Oder dein Cousin ist weg.", "quiet"), pre=0.3, push=0.14, drone=1.8,
                 actors=[CLOSE("Rashid", mood="cold", gaze=(0, 0))]),
            dict(bg=B, dur=0.9, push=0.18, drone=1.8, actors=[CLOSE("Mo", mood="shock", gaze=(-1, 0))]),
            dict(bg=B, dur=1.6, time=("NOCH 7 TAGE", "bis Rashid zurückkommt")),
            # SZENE 1 – Treppenhaus: Tarek ist weg
            dict(bg="stairs", flicker=True, shake=True, tag="panicked, shouting", line=("Mo", "Tarek?! Tarek!", "shout"), pre=0.3,
                 actors=[CLOSE("Mo", mood="shock", gaze=(1, -0.5))]),
            dict(bg=None, dur=1.5, phone_closeup=("Mo", "3 verpasste Anrufe", "21:14")),
            dict(bg="stairs", flicker=True, tag="scared, quiet", line=("Mo", "Sein Handy… er geht nie ohne sein Handy.", "quiet"), drone=1.5,
                 actors=[CLOSE("Mo", mood="sad", gaze=(0, 1))]),
            # SZENE 2 – Hof: der Fremde
            dict(bg=B, tag="calm, low", line=("Ilyas", "Suchst du deinen Cousin?", "quiet"), pre=0.5,
                 actors=[A("Mo", 300, 900, 150, mood="shock", gaze=(1, 0)), A("Ilyas", 780, 880, 155, mood="cold", duffel=True, gaze=(-1, 0))]),
            dict(bg=B, shake=True, tag="aggressive", line=("Mo", "Wer bist du?!", "shout"), actors=[CLOSE("Mo", mood="angry", gaze=(1, 0))]),
            dict(bg=B, tag="calm, serious", line=("Ilyas", "Er ist bei Hakan. Er lebt. Beeil dich.", "quiet"), pre=0.4, drone=1.5,
                 actors=[CLOSE("Ilyas", mood="cold", gaze=(-1, 0))]),
            # MITTEN IM VIDEO: Mo spricht in die Kamera – Call to Action
            dict(bg=B, mid_cta=True, tag="urgent, breaking the fourth wall, low",
                 line=("Mo", "Warte mal, warte mal… Wenn du wissen willst, wie's weitergeht – folg uns. Jetzt.", None), pre=0.3, post=0.4,
                 actors=[CLOSE("Mo", mood="smirk", gaze=(0, 0))]),
            # SZENE 3 – Hinterzimmer
            dict(bg=BR, tea=True, tag="scared, shaky", line=("Tarek", "Die standen vor meiner Tür, Mo. Die wussten alles.", None), pre=0.3,
                 actors=[A("Tarek", 300, 900, 150, mood="sad", tear=True, gaze=(1, 0)), A("Hakan", 770, 940, 160, mood="cold", gaze=(-1, 0))]),
            dict(bg=BR, tag="serious, deep", line=("Hakan", "Rashid wusste, wo er wohnt. Wann er allein ist.", "quiet"),
                 actors=[CLOSE("Hakan", mood="cold", gaze=(-1, 0))]),
            dict(bg=BR, tag="cold, quiet", line=("Hakan", "Einer von euch hat geredet.", "quiet"), pre=0.6, post=0.5, push=0.14, drone=1.7,
                 actors=[CLOSE("Hakan", mood="cold", gaze=(0, 0))]),
            dict(bg=BR, shake=True, tag="hurt, angry", line=("Tarek", "Ich war's nicht! Ich schwör's dir, Mo!", "shout"),
                 actors=[CLOSE("Tarek", mood="sad", tear=True, gaze=(1, 0))]),
            dict(bg=BR, tag="serious, deep", line=("Hakan", "Sieben Tage, Junge. Danach kann ich euch nicht mehr schützen.", "quiet"), drone=1.6,
                 actors=[CLOSE("Hakan", mood="cold", gaze=(-1, 0))]),
            dict(bg=BR, tag="cold, low", line=("Mo", "Und genau heute zieht ein Fremder in den Block…", "quiet"), drone=1.5,
                 actors=[CLOSE("Mo", mood="angry", gaze=(1, 0))]),
            # SZENE 4 – Hof: das Foto
            dict(bg=B, dur=1.4, push=0.05, actors=[A("Ilyas", 760, 880, 150, mood="cold", phone_ear=True, gaze=(1, 0)),
                                                   A("Mo", -100, 960, 160, x_to=260, mood="cold", gaze=(1, 0))]),
            dict(bg=None, dur=1.8, phone_closeup=("Rashid", "Foto empfangen", "23:07")),
            dict(bg=B, tag="cold, threatening, quiet", line=("Rashid", "Ich seh dich, Mo. Tick tack.", "quiet"), drone=1.7,
                 actors=[CLOSE("Rashid", mood="cold", gaze=(0, 0))]),
            dict(bg=B, tag="shocked, whisper", line=("Mo", "Das… bin ich.", "whisper"), pre=0.3, drone=1.8, push=0.16,
                 actors=[CLOSE("Mo", mood="shock", phone=True, gaze=(0, 0))]),
            dict(bg=B, tag="cold, quiet, dangerous", line=("Ilyas", "Gib mir das Handy, Mo.", "quiet"), pre=0.6, post=0.3, push=0.16, drone=1.9,
                 actors=[CLOSE("Ilyas", mood="cold", gaze=(0, 0))]),
            dict(bg=B, shake=True, tag="cold, defiant, low", line=("Mo", "Komm und hol's dir.", None), pre=0.5, post=0.9, push=0.18, drone=1.9,
                 actors=[CLOSE("Mo", mood="angry", phone=True, gaze=(0, 0))]),
        ],
    )


def s2_folge02():
    """Staffel 2 „7 TAGE“, Folge 2 – Noch 6 Tage."""
    B, ST, P = "block", "studio", "rooftop"
    return staffel2_basis(
        2,
        hook="MEIN BESTER FREUND?!",
        hook_shots=2, badge="NOCH 6 TAGE", loop_text=(4.5, 11.5, "Am Ende siehst du, wer lügt."),
        ende="NOCH 5 TAGE…",
        cta=dict(text="Folge 3 kommt – folge, damit du sie nicht verpasst",
                 line=("Mo", "Jonas oder Ilyas – wem traust du? Schreib's in die Kommentare.", "low, serious")),
        shots=[
            # COLD OPEN – Jonas steigt zu Vito ins Auto
            dict(bg=P, dur=1.6, push=0.06, drone=1.6,
                 actors=[A("Vito", 860, 1010, 85, mood="smirk", gaze=(-1, 0)), A("Jonas", 330, 1020, 85, x_to=600, mood="nervous", gaze=(1, 0)),
                         A("_car", 680, 1290, 0.95), A("Mo", 120, 1180, 210, mood="shock", gaze=(1, -0.3))]),
            dict(bg=P, tag="whispers, heartbroken", line=("Mo", "Nein… nicht du, Jonas.", "whisper"), pre=0.2, post=0.4, push=0.16, drone=1.8,
                 actors=[CLOSE("Mo", mood="shock", tear=True, gaze=(1, 0))]),
            dict(bg=B, dur=1.6, time=("NOCH 6 TAGE", "12 Stunden vorher")),
            # SZENE 1 – Hof: Mo gegen Ilyas
            dict(bg=B, shake=True, tag="angry, shouting", line=("Mo", "Woher hast du ein Foto von mir?! Von Rashid?!", "shout"), pre=0.3,
                 actors=[A("Mo", 330, 880, 155, mood="angry", point=True, gaze=(1, 0)), A("Ilyas", 760, 890, 155, mood="cold", gaze=(-1, 0))]),
            dict(bg=B, tag="calm, low", line=("Ilyas", "Weil er mir dasselbe geschickt hat. Eine Warnung.", "quiet"), pre=0.4, drone=1.4,
                 actors=[CLOSE("Ilyas", mood="cold", gaze=(-1, 0))]),
            dict(bg=B, shake=True, tag="aggressive", line=("Mo", "Wer bist du?!", "shout"), actors=[CLOSE("Mo", mood="angry", gaze=(1, 0))]),
            dict(bg=B, tag="quiet, serious", line=("Ilyas", "Ich bin nicht dein Feind, Mo.", "quiet"), pre=0.6, post=0.4, push=0.12, drone=1.5,
                 actors=[CLOSE("Ilyas", mood="sad", gaze=(-1, 0))]),
            dict(bg=B, tag="suspicious, loud", line=("Tarek", "Lass ihn nicht gehen! Der lügt doch!", "shout"),
                 actors=[A("Ilyas", 760, 890, 150, x_to=1350, mood="cold", duffel=True, gaze=(1, 0)),
                         A("Tarek", -150, 900, 150, x_to=280, mood="angry", point=True, gaze=(1, 0))]),
            dict(bg=B, dur=1.0, push=0.12, drone=1.5, actors=[CLOSE("Mo", mood="nervous", gaze=(1, 0))]),
            dict(bg=B, tag="angry, low", line=("Tarek", "Mo! Seit der hier ist, geht alles kaputt.", None),
                 actors=[CLOSE("Tarek", mood="angry", gaze=(-1, 0))]),
            # MITTEN IM VIDEO: Tarek spricht in die Kamera
            dict(bg=B, mid_cta=True, tag="urgent, breaking the fourth wall",
                 line=("Tarek", "Warte mal, warte mal… Du willst wissen, wer der Verräter ist? Dann folg uns. Jetzt.", None), pre=0.3, post=0.4,
                 actors=[CLOSE("Tarek", mood="smirk", gaze=(0, 0))]),
            # SZENE 2 – Studio: Jonas und das Geld
            dict(bg=ST, dur=1.3, time=("NÄCHSTER\nMORGEN", "Studio")),
            dict(bg=ST, desk=True, tag="nervous, quick", line=("Jonas", "Hier. Zehntausend. Für Rashid.", "quiet"), pre=0.3,
                 actors=[A("Jonas", 320, 880, 150, mood="nervous", card=True, gaze=(1, 0)), A("Mo", 760, 900, 155, mood="shock", gaze=(-1, 0))]),
            dict(bg=ST, tag="shocked", line=("Mo", "Woher hast du zehntausend, Jonas?", None), actors=[CLOSE("Mo", mood="shock", gaze=(-1, 0))]),
            dict(bg=ST, tag="avoiding, nervous", line=("Jonas", "Frag nicht, woher. Nimm einfach.", "quiet"),
                 actors=[CLOSE("Jonas", mood="nervous", card=True, gaze=(1, 1))]),
            dict(bg=ST, tag="cold", line=("Mo", "Gestern hattest du nicht mal Geld für 'nen Döner.", None), actors=[CLOSE("Mo", mood="cold", gaze=(-1, 0))]),
            dict(bg=ST, shake=True, tag="defensive, angry", line=("Jonas", "Willst du Tarek retten oder Fragen stellen?!", "shout"),
                 actors=[CLOSE("Jonas", mood="angry", gaze=(1, 0))]),
            dict(bg=ST, dur=1.1, push=0.14, drone=1.6, actors=[CLOSE("Mo", mood="sad", gaze=(-1, 1))]),
            dict(bg=ST, tag="low, thoughtful", line=("Mo", "Jonas lügt nie. Warum jetzt?", "quiet"), drone=1.5,
                 actors=[CLOSE("Mo", mood="cold", gaze=(-1, 0))]),
            # SZENE 3 – Parkdeck: Mo folgt Jonas
            dict(bg=P, dur=1.3, time=("23:10 UHR", "Parkdeck")),
            dict(bg=P, tag="smooth", line=("Vito", "Pünktlich. Steig ein.", None), pre=0.4, drone=1.5,
                 actors=[A("Vito", 860, 1010, 85, mood="smirk", gaze=(-1, 0)), A("Jonas", 330, 1020, 85, x_to=600, mood="nervous", gaze=(1, 0)),
                         A("_car", 680, 1290, 0.95), A("Mo", 120, 1180, 210, mood="shock", gaze=(1, -0.3))]),
            dict(bg=P, tag="cold, smooth", line=("Vito", "Hast du die Dateien?", "quiet"), actors=[CLOSE("Vito", mood="cold", gaze=(1, 0))]),
            dict(bg=P, tag="nervous, quiet", line=("Jonas", "Morgen. Versprochen.", "quiet"), drone=1.6,
                 actors=[CLOSE("Jonas", mood="nervous", gaze=(-1, 1))]),
            dict(bg=P, tag="cold, smooth, threatening", line=("Vito", "Morgen, Jonas. Sonst weiß Mo alles.", "quiet"), drone=1.7, push=0.14,
                 actors=[CLOSE("Vito", mood="smirk", gaze=(1, 0))]),
            dict(bg=P, tag="whispers, heartbroken", line=("Mo", "Nein… nicht du, Jonas.", "whisper"), pre=0.2, post=0.4, push=0.16, drone=1.8,
                 actors=[CLOSE("Mo", mood="shock", tear=True, gaze=(1, 0))]),
            dict(bg=P, tag="whispers, calm", line=("Ilyas", "Jetzt glaubst du mir.", "whisper"), pre=0.7, post=0.8, push=0.16, drone=1.9,
                 actors=[CLOSE("Ilyas", mood="cold", gaze=(1, 0))]),
        ],
    )


def s2_folge03():
    """Staffel 2 „7 TAGE“, Folge 3 – Noch 5 Tage."""
    B, ST, SW = "block", "studio", "stairs"
    return staffel2_basis(
        3,
        hook="WAS HAST DU VERKAUFT?!",
        hook_shots=2, badge="NOCH 5 TAGE", loop_text=(4.5, 11.5, "Am Ende ist alles weg…"),
        ende="NOCH 4 TAGE…",
        cta=dict(text="Folge 4 kommt – folge, damit du sie nicht verpasst",
                 line=("Mo", "Hat Jonas meinen Song verkauft? Schreib's in die Kommentare.", "low, serious")),
        shots=[
            # COLD OPEN – Mo stellt Jonas im Studio
            dict(bg=ST, desk=True, shake=True, tag="furious, shouting", line=("Mo", "Was hast du Vito verkauft, Jonas?!", "shout"), pre=0.1, drone=1.7,
                 actors=[A("Mo", 330, 880, 160, mood="angry", point=True, gaze=(1, 0)), A("Jonas", 770, 900, 150, mood="nervous", gaze=(-1, 1))]),
            dict(bg=ST, dur=0.8, push=0.18, drone=1.8, actors=[CLOSE("Jonas", mood="sad", gaze=(0, 1))]),
            dict(bg=ST, dur=1.6, time=("NOCH 5 TAGE", "Studio, 9 Uhr morgens")),
            # SZENE 1 – Studio: Jonas schweigt
            dict(bg=ST, shake=True, tag="angry, loud", line=("Mo", "Ich hab dich gesehen! Parkdeck! In seinem Auto!", "shout"),
                 actors=[CLOSE("Mo", mood="angry", gaze=(1, 0))]),
            dict(bg=ST, tag="quiet, pained", line=("Jonas", "Ich kann's dir nicht sagen, Mo. Noch nicht.", "quiet"), drone=1.5,
                 actors=[CLOSE("Jonas", mood="sad", gaze=(-1, 1))]),
            dict(bg=ST, tag="hurt, low", line=("Mo", "Zehn Jahre, Jonas. Zehn Jahre!", None), push=0.12,
                 actors=[CLOSE("Mo", mood="sad", tear=True, gaze=(1, 0))]),
            dict(bg=ST, tag="pleading, quiet", line=("Jonas", "Vertrau mir. Nur noch ein paar Tage.", "quiet"),
                 actors=[CLOSE("Jonas", mood="nervous", gaze=(-1, 0))]),
            dict(bg=ST, tag="cold, final", line=("Mo", "Raus. Geh zu deinem neuen Freund.", "quiet"), pre=0.4, post=0.5, push=0.16, drone=1.8,
                 actors=[CLOSE("Mo", mood="cold", gaze=(1, 0))]),
            dict(bg=ST, dur=1.0, actors=[A("Jonas", 700, 900, 150, x_to=1350, mood="sad", gaze=(1, 1))]),
            # SZENE 2 – Hof: Emre hat einen Plan
            dict(bg=B, tag="eager, friendly", line=("Emre", "Mo! Warte. Ich hab gehört, was los ist.", None), pre=0.3,
                 actors=[A("Mo", 300, 900, 150, mood="cold", gaze=(1, 0)), A("Emre", 1300, 900, 150, x_to=780, mood="smirk", gaze=(-1, 0))]),
            dict(bg=B, tag="tired, cold", line=("Mo", "Nicht jetzt, Emre.", "quiet"), actors=[CLOSE("Mo", mood="cold", gaze=(1, 0))]),
            dict(bg=B, tag="confident, quick", line=("Emre", "Ich hab einen Plan. Konzert im Hof. Jeder aus dem Block zahlt.", None),
                 actors=[CLOSE("Emre", mood="smirk", gaze=(-1, 0))]),
            dict(bg=B, tag="mocking, loud", line=("Tarek", "Fünfzigtausend mit Eintritt? Träum weiter, Bruder.", None),
                 actors=[A("Tarek", -150, 900, 150, x_to=280, mood="angry", gaze=(1, 0)), A("Emre", 780, 900, 150, mood="cold", gaze=(-1, 0))]),
            dict(bg=B, tag="smooth, persuasive", line=("Emre", "Nicht mit Eintritt. Mit Mos Song. Zweihunderttausend Klicks.", "quiet"),
                 actors=[CLOSE("Emre", mood="smirk", gaze=(-1, 0))]),
            dict(bg=B, tag="low, serious", line=("Mo", "Der Song ist alles, was ich noch hab.", "quiet"), push=0.12,
                 actors=[CLOSE("Mo", mood="sad", gaze=(1, 0))]),
            # MITTEN IM VIDEO: Emre spricht in die Kamera
            dict(bg=B, mid_cta=True, tag="urgent, breaking the fourth wall, low",
                 line=("Emre", "Warte mal, warte mal… Du willst wissen, ob der Plan klappt? Dann folg uns. Jetzt.", None), pre=0.3, post=0.4,
                 actors=[CLOSE("Emre", mood="smirk", gaze=(0, 0))]),
            # SZENE 3 – Treppenhaus: Ilyas warnt
            dict(bg=SW, dur=1.3, time=("AM ABEND", "Treppenhaus")),
            dict(bg=SW, flicker=True, tag="quiet, serious", line=("Ilyas", "Trau nicht jedem, der dir helfen will, Mo.", "quiet"), drone=1.5,
                 actors=[A("Ilyas", 760, 880, 155, mood="cold", gaze=(-1, 0)), A("Mo", 320, 900, 150, mood="cold", gaze=(1, 0))]),
            dict(bg=SW, tag="cold, low", line=("Mo", "Ich trau gerade niemandem. Nicht mal dir.", None),
                 actors=[CLOSE("Mo", mood="angry", gaze=(1, 0))]),
            dict(bg=SW, shake=True, tag="panicked, out of breath", line=("Tarek", "Mo! Guck auf dein Handy! Sofort!", "shout"),
                 actors=[A("Tarek", -150, 900, 150, x_to=300, mood="shock", phone=True, gaze=(1, 0)), A("Mo", 760, 900, 150, mood="shock", gaze=(-1, 0))]),
            dict(bg=None, dur=1.8, phone_closeup=("Nachtwerk", "Song entfernt!", "23:52")),
            dict(bg=SW, tag="shocked, whisper", line=("Mo", "Gelöscht? Überall?", "whisper"), pre=0.3, push=0.16, drone=1.8,
                 actors=[CLOSE("Mo", mood="shock", phone=True, gaze=(0, 0))]),
            dict(bg=SW, tag="angry, quiet", line=("Tarek", "Nachtwerk Records. Das ist Vitos Label.", "quiet"), drone=1.8,
                 actors=[CLOSE("Tarek", mood="angry", gaze=(1, 0))]),
            dict(bg=SW, tag="slow, cold, realizing", line=("Mo", "Nur einer hatte die Dateien…", "quiet"), pre=0.4, push=0.16, drone=1.9,
                 actors=[CLOSE("Mo", mood="cold", gaze=(0, 0))]),
            dict(bg=SW, shake=True, tag="whisper, betrayed", line=("Mo", "Jonas.", "whisper"), pre=0.5, post=0.9, push=0.2, drone=2.0,
                 actors=[CLOSE("Mo", mood="angry", tear=True, gaze=(0, 0))]),
        ],
    )


def s2_folge04():
    """Staffel 2 „7 TAGE“, Folge 4 – Noch 4 Tage."""
    B, ST, SW = "block", "studio", "stairs"
    return staffel2_basis(
        4,
        hook="ER RAPPT MEINEN SONG.",
        hook_shots=2, badge="NOCH 4 TAGE", loop_text=(5.0, 11.5, "Warte, bis du siehst, wer ihn verkauft hat…"),
        ende="NOCH 3 TAGE…",
        cta=dict(text="Folge 5 kommt – folge, damit du sie nicht verpasst",
                 line=("Mo", "Tarek, Jonas oder Ilyas – wer war's? Schreib's in die Kommentare.", "low, serious")),
        shots=[
            # COLD OPEN – Emre rappt Mos Song auf Vitos Bühne
            dict(bg=ST, sweep=True, beat=1.0, pre=0.1, push=0.08, label="EMRE ♪", tag="rapping, confident, rhythmic",
                 line=("Emre", "Grauer Beton, doch mein Kopf ist in Farbe – kein Cent auf dem Konto, nur Hunger und Narben.", None),
                 actors=[A("Vito", 840, 1000, 120, mood="smirk", gaze=(-1, 0)), A("Emre", 420, 900, 165, rap=True, mood="smirk")]),
            dict(bg=ST, beat=0.5, shake=True, tag="shocked, whisper, furious", line=("Mo", "Das… ist MEIN Text.", "whisper"), pre=0.05, push=0.2, drone=1.9,
                 actors=[CLOSE("Mo", mood="shock", gaze=(-1, 0))]),
            dict(bg=ST, beat=0.4, shake=True, tag="screaming, betrayed", line=("Tarek", "EMRE?! Mein eigener Bruder?!", "shout"), pre=0.05, drone=1.9,
                 actors=[CLOSE("Tarek", mood="angry", gaze=(-1, 0))]),
            dict(bg=ST, dur=1.6, time=("NOCH 4 TAGE", "Nachtwerk Showcase")),
            # SZENE 1 – Showcase: Vito stellt seinen neuen Star vor
            dict(bg=ST, sweep=True, tag="smooth, amused, arrogant", line=("Vito", "Darf ich vorstellen? Nachtwerks neuer Star.", None), pre=0.1,
                 actors=[A("Emre", 330, 900, 150, mood="smirk", gaze=(1, 0)), A("Vito", 760, 900, 155, mood="smirk", gaze=(-1, 0))]),
            dict(bg=ST, shake=True, tag="furious, shouting", line=("Tarek", "Du verkaufst Mo für 'nen Vertrag?!", "shout"),
                 actors=[A("Tarek", -150, 900, 155, x_to=320, mood="angry", point=True, gaze=(1, 0)), A("Emre", 780, 900, 150, mood="cold", gaze=(-1, 0))]),
            dict(bg=ST, tag="cold, calm, arrogant", line=("Emre", "Irgendwer muss das Geld ja ranschaffen, Bruder.", "quiet"), push=0.12, drone=1.6,
                 actors=[CLOSE("Emre", mood="cold", gaze=(-1, 0))]),
            dict(bg=ST, tag="cold, cutting", line=("Emre", "Mo bringt nie im Leben Fünfzigtausend. Ich schon.", "quiet"), drone=1.6,
                 actors=[CLOSE("Emre", mood="smirk", gaze=(0, 0))]),
            dict(bg=ST, tag="low, dangerous", line=("Mo", "Mit meinem Song.", "quiet"), pre=0.2, push=0.16, drone=1.8,
                 actors=[CLOSE("Mo", mood="angry", gaze=(1, 0))]),
            dict(bg=ST, tag="smug, smooth", line=("Vito", "Dein Song? Lies den Vertrag, Mo. Der gehört jetzt uns.", None), push=0.12,
                 actors=[CLOSE("Vito", mood="smirk", gaze=(-1, 0))]),
            dict(bg=ST, shake=True, tag="shouting, desperate", line=("Mo", "Wer hat dir die Dateien gegeben?!", "shout"), drone=1.8,
                 actors=[CLOSE("Mo", mood="angry", point=True, gaze=(1, 0))]),
            dict(bg=ST, tag="whisper, cruel, amused", line=("Vito", "Frag deinen besten Freund.", "whisper"), pre=0.3, post=0.4, push=0.18, drone=2.0,
                 actors=[CLOSE("Vito", mood="smirk", gaze=(0, 0))]),
            # MITTEN IM VIDEO: Emre (der Böse) spricht in die Kamera
            dict(bg=ST, mid_cta=True, tag="smug, breaking the fourth wall, low",
                 line=("Emre", "Warte mal, warte mal… Du hasst mich jetzt, oder? Folg uns. Es wird noch schlimmer.", None), pre=0.2, post=0.4,
                 actors=[CLOSE("Emre", mood="smirk", gaze=(0, 0))]),
            # SZENE 2 – Treppenhaus: Jonas schwört
            dict(bg=SW, dur=1.3, time=("2 STUNDEN\nSPÄTER", "Treppenhaus")),
            dict(bg=SW, flicker=True, shake=True, tag="desperate, shouting", line=("Jonas", "Mo! Ich hab Vito nichts gegeben! Nichts!", "shout"),
                 actors=[A("Jonas", 330, 900, 150, mood="sad", tear=True, gaze=(1, 0)), A("Mo", 770, 900, 155, mood="angry", gaze=(-1, 0))]),
            dict(bg=SW, tag="crying, desperate", line=("Jonas", "Ich war in seinem Auto, ja! Aber nicht wegen dem Song!", None),
                 actors=[CLOSE("Jonas", mood="sad", tear=True, gaze=(1, 0))]),
            dict(bg=SW, tag="low, thinking, cold", line=("Mo", "Dann pass auf. Morgen, sechs Uhr, Garage. Nur wir vier.", "quiet"), drone=1.5,
                 actors=[A("Tarek", 180, 1000, 120, mood="cold", gaze=(1, 0)), A("Mo", 540, 900, 160, mood="cold", gaze=(0, 0)),
                         A("Ilyas", 880, 1000, 120, mood="cold", gaze=(-1, 0))]),
            # SZENE 3 – Nachts: Rashid weiß es
            dict(bg=None, dur=1.8, phone_closeup=("Rashid", "Garage. 6 Uhr. Ich bin da.", "02:14")),
            dict(bg=B, tag="cold, quiet, threatening", line=("Rashid", "Vier Tage, Mo. Ich hör alles.", "quiet"), drone=1.8,
                 actors=[CLOSE("Rashid", mood="cold", gaze=(0, 0))]),
            dict(bg=SW, tag="shocked, whisper", line=("Mo", "Nur vier Leute wussten das…", "whisper"), pre=0.2, push=0.16, drone=1.8,
                 actors=[CLOSE("Mo", mood="shock", phone=True, gaze=(0, 0))]),
            dict(bg=SW, dur=0.6, shake=True, push=0.2, drone=2.0, actors=[CLOSE("Tarek", mood="cold", gaze=(0, 0))]),
            dict(bg=SW, dur=0.6, shake=True, push=0.2, drone=2.0, actors=[CLOSE("Jonas", mood="nervous", gaze=(0, 0))]),
            dict(bg=SW, dur=0.6, shake=True, push=0.2, drone=2.0, actors=[CLOSE("Ilyas", mood="cold", gaze=(0, 0))]),
            dict(bg=SW, shake=True, tag="whisper, cold, betrayed", line=("Mo", "Einer von euch… lügt mir ins Gesicht.", "whisper"), pre=0.2, post=0.9, push=0.2, drone=2.0,
                 actors=[CLOSE("Mo", mood="angry", gaze=(0, 0))]),
        ],
    )


def lerp(a, b, k):
    return a + (b - a) * k


def build(teil):
    ep = {"teil-01": teil01, "16bars-teil-01": teil01_16bars, "16bars-teil-02": teil02_16bars,
          "16bars-teil-03": teil03_16bars, "16bars-s2-folge-01": s2_folge01,
          "16bars-s2-folge-02": s2_folge02, "16bars-s2-folge-03": s2_folge03,
          "16bars-s2-folge-04": s2_folge04}[teil]()
    voices = json.loads(Path(ep["voices"]).read_text()) if ep.get("tts") == "elevenlabs" else None
    if voices and ep.get("voice_override"):  # z. B. Mo ab Teil 3 mit neuer Stimme
        voices.update(ep["voice_override"])
    work = ROOT / "output" / teil / "cartoon"
    work.mkdir(parents=True, exist_ok=True)

    # 1. Stimmen + Zeitplan
    shots = ep["shots"]
    if ep.get("time_as_overlay"):  # keine schwarzen Zeittafeln: als Banner über die nächste Einstellung legen
        merged = []
        for i, s in enumerate(shots):
            if s.get("time") and i + 1 < len(shots):
                shots[i + 1]["time_overlay"] = s["time"]
                if s["time"][0].startswith("NOCH"):
                    shots[i + 1]["badge_start"] = True
                continue
            merged.append(s)
        shots = ep["shots"] = merged
    t_acc = 0.0
    fast = ep.get("fast_open", 0)  # in den ersten X Sekunden keine Pausen
    for i, s in enumerate(shots):
        if "line" not in s and fast and t_acc < fast:
            s["dur"] = min(s.get("dur", 1.0), 0.7)
        if "line" in s:
            spk, text, fx = s["line"]
            print(f"Stimme {i + 1:02d}: {spk}: {text}", flush=True)
            if voices:
                s["audio"] = make_line_elevenlabs(work, ep["cache"], i, spk, text, fx, s.get("tag"), voices,
                                                  ep.get("tempo", {}).get(spk, ep.get("tempo_all", 1.0)))
            else:
                s["audio"] = make_line(work, i, spk, text, fx)
            s["env"] = envelope(s["audio"])
            s["start"] = s.get("pre", ep.get("pre", 0.25))
            post = s.get("post", ep.get("post", 0.4))
            if fast and t_acc < fast:
                s["start"], post = min(s["start"], 0.08), min(post, 0.12)
            s["dur"] = s["start"] + len(s["audio"]) / SR + post
        t_acc += s.get("dur", 0)
    # Endkarte, optional mit Call to Action (gesprochen + Text + Folgen-Button)
    cta = ep.get("cta")
    end_dur = 2.4
    if cta and cta.get("line"):
        spk, text, tag = cta["line"]
        cta["audio"] = make_line_elevenlabs(work, ep["cache"], 99, spk, text, None, tag, voices,
                                            ep.get("tempo", {}).get(spk, ep.get("tempo_all", 1.0)))
        cta["env"] = envelope(cta["audio"])
        end_dur = max(end_dur, 0.6 + len(cta["audio"]) / SR + 0.7)
    total = sum(s["dur"] for s in shots) + end_dur

    # 2. Ton mischen
    mix = np.zeros(int(SR * (total + 0.5)), dtype=np.float32)
    amb = None
    if ep.get("ambience"):  # Stadt + Wind statt Drone (keine Töne/Instrumente)
        reps = int((total + 1) * SR) // 1 + 1
        out_amb = load_sfx(ep["ambience"], work)
        in_amb = load_sfx(ep["ambience"], work, af="lowpass=f=500,volume=1.4")
        amb = {False: np.tile(out_amb, reps // len(out_amb) + 1), True: np.tile(in_amb, reps // len(in_amb) + 1)}
    files = {k: load_sfx(v, work) for k, v in ep.get("sfx_files", {}).items()}
    # Durchlaufende Geräusch-Schleifen (z. B. Uhr), Lautstärke pro Einstellung: Zahl oder (von, bis) als Rampe
    loops = {}
    for k, v in ep.get("loops", {}).items():
        a_ = load_sfx(v, work)
        loops[k] = np.tile(a_, int((total + 1) * SR) // len(a_) + 1)
    beat = None
    if any(s.get("beat") for s in shots):
        beat = beatbox_track(ep["beatbox"], total, work) if ep.get("beatbox") else beat_track(total)
    t0 = 0.0
    for s in shots:
        a = int(t0 * SR)
        n = int(s["dur"] * SR)
        if ep.get("sfx") is False:
            pass
        elif amb is not None:
            indoor = s.get("bg") in ep.get("indoor", ())
            mix[a:a + n] += 0.22 * s.get("drone", 1.0) * amb[indoor][a:a + n]
        else:
            mix[a:a + n] += drone(s["dur"], s.get("drone", 1.0))[:n]
        if beat is not None and s.get("beat"):  # Beat läuft durchgehend, Lautstärke pro Einstellung
            mix[a:a + n] += s["beat"] * beat[a:a + n]
        if "audio" in s:
            st = int((t0 + s["start"]) * SR)
            mix[st:st + len(s["audio"])] += s["audio"]
        for k_, vol in ({} if ep.get("sfx") is False else s.get("loops", {})).items():
            v0, v1 = vol if isinstance(vol, tuple) else (vol, vol)
            mix[a:a + n] += loops[k_][a:a + n] * np.linspace(v0, v1, len(loops[k_][a:a + n]))
        for item in ([] if ep.get("sfx") is False else s.get("sfx", [])):
            at, kind = item[0], item[1]
            gain = item[2] if len(item) > 2 else 0.6
            if at < 0:  # negative Zeit = ab Ende der Einstellung
                at = s["dur"] + at
            snd = gain * files[kind] if kind in files else {"buzz": sfx_buzz(1.0), "ping": sfx_ping(), "heart": sfx_heartbeat(s["dur"]), "car": sfx_car(s["dur"]),
                   "whoosh": sfx_whoosh()}[kind]
            st = int((t0 + at) * SR)
            mix[st:st + len(snd)] += snd[:len(mix) - st]
        t0 += s["dur"]
    if ep.get("sfx") is not False:
        hit = 1.15 * files["hit"] if "hit" in files else sfx_hit()
        mix[int(t0 * SR):int(t0 * SR) + len(hit)] += hit[:len(mix) - int(t0 * SR)]
    if cta and "audio" in cta:
        st = int((t0 + 0.6) * SR)
        mix[st:st + len(cta["audio"])] += cta["audio"][:len(mix) - st]
    mix = np.clip(mix / max(1.0, np.max(np.abs(mix)) / 0.95), -1, 1)
    wav = work / "ton.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    # 3. Bilder rendern
    out = ROOT / "folgen" / ep.get("out", f"{teil}_cartoon.mp4")
    out.parent.mkdir(exist_ok=True)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-crf", "21", "-preset", "medium",
                             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)],
                            stdin=subprocess.PIPE)
    bgs = {}
    t0 = 0.0
    for si, s in enumerate(shots):
        frames = int(round(s["dur"] * FPS))
        bg = None
        if s.get("bg"):
            bg = bgs.setdefault(s["bg"], C.background(s["bg"]))
            if s.get("mid_cta"):  # Szene „eingefroren“: Hintergrund grau, Figur spricht in die Kamera
                from PIL import ImageOps
                bg = Image.blend(ImageOps.grayscale(bg).convert("RGB"), Image.new("RGB", (W, H)), 0.35)
        speaker, text, fx = s.get("line", (None, "", None))
        for f in range(frames):
            lt, t = f / FPS, t0 + f / FPS
            k = lt / s["dur"]
            if s.get("phone_closeup"):
                frame = Image.new("RGB", (W, H))
                phone_closeup(frame, lt, s["phone_closeup"])
            elif s.get("time"):
                frame = Image.new("RGB", (W, H))
                time_card(frame, lt, s["dur"], bg, *s["time"])
            elif s.get("card_closeup"):
                frame = Image.new("RGB", (W, H))
                card_closeup(frame, lt, bg)
            else:
                frame = bg.copy()
                zoom = 1 + s.get("push", 0.06) * k
                if ep.get("punch"):  # kurzer Zoom-Ruck bei jedem Schnitt
                    zoom += 0.06 * max(0.0, 1 - lt / 0.18)
                d = ImageDraw.Draw(frame)
                if s.get("table"):
                    C.shisha_table(d, W / 2 + 120, 1330)
                if s.get("tea"):
                    C.tea_table(d, W / 2 + 160, 1330)
                if s.get("car"):
                    cx_, cy_, cs_ = s["car"]
                    C.car(d, W / 2 + (cx_ - W / 2) * zoom, H / 2 + (cy_ - H / 2) * zoom, cs_ * zoom)
                for a in s["actors"]:
                    if a["name"] == "_car":  # Auto als Ebene zwischen den Figuren (Figuren dahinter, andere davor)
                        C.car(d, W / 2 + (a["x"] - W / 2) * zoom, H / 2 + (a["y"] - H / 2) * zoom, a["r"] * zoom)
                        continue
                    x, y, r = lerp(a["x"], a.get("x_to", a["x"]), k), lerp(a["y"], a.get("y_to", a["y"]), k), lerp(a["r"], a.get("r_to", a["r"]), k)
                    talk = 0.0
                    if a["name"] == speaker and fx not in ("phone", "thought"):
                        idx = int((lt - s["start"]) * FPS)
                        if 0 <= idx < len(s["env"]):
                            talk = float(s["env"][idx])
                    X, Y = W / 2 + (x - W / 2) * zoom, H / 2 + (y - H / 2) * zoom
                    C.draw_char(frame, a["name"], X, Y, r * zoom, t, talk=talk, mood=a.get("mood", "neutral"),
                                gaze=a.get("gaze", (0, 0)), blink=C.blinking(t, a["name"]), phone=a.get("phone", False),
                                point=a.get("point", False), phone_ear=a.get("phone_ear", False), tear=a.get("tear", False),
                                card=a.get("card", False), rap=a.get("rap", False), hand=a.get("hand", 0), gift=a.get("gift", False),
                                duffel=a.get("duffel", False))
                    if s.get("smoke"):
                        smoke(frame, t, X, Y - r * zoom * 0.2, r * zoom)
                if s.get("desk"):  # Mischpult vor den Figuren
                    C.studio_desk(ImageDraw.Draw(frame), W / 2, 1290 + 60 * zoom)
                if s.get("sweep"):
                    light_sweep(frame, k)
                if s.get("flicker"):
                    flicker(frame, t)
                ws = s.get("wobble", 0)
                if ep.get("tension_wobble") and not ws and s.get("drone", 1.0) >= 1.4:  # Spannung = Bild wackelt
                    ws = min(1.0, (s["drone"] - 1.2) * 1.6)
                if ws:
                    frame = wobble(frame, t, ws)
                if s.get("shake"):
                    frame = frame.transform(frame.size, Image.AFFINE, (1, 0, int(8 * math.sin(t * 23)), 0, 1, int(6 * math.cos(t * 19))))
            if s.get("mid_cta") and lt >= 0.3:
                follow_button(frame, lt, y=430)
            if text and lt >= s.get("start", 0) - 0.05:
                C.caption(frame, s.get("label", speaker), text)
            if s.get("time_overlay"):
                time_banner(frame, lt, *s["time_overlay"])
            if s.get("badge_start"):
                ep["_badge_on"] = True
            if ep.get("badge") and ep.get("_badge_on"):
                badge(frame, ep["badge"])
            if si < ep.get("hook_shots", 0):
                if ep.get("hook_big"):
                    hook_box(frame, ep["hook"])
                else:
                    top_text(frame, ep["hook"])
            lt2 = ep.get("loop_text")
            if lt2 and lt2[0] <= t < lt2[1] and si >= ep.get("hook_shots", 0):
                hook_box(frame, lt2[2], size=60, col=(255, 230, 80), box=(14, 12, 20))
            proc.stdin.write(frame.tobytes())
        t0 += s["dur"]
        print(f"Szene-Bild {si + 1:02d}/{len(shots)} · {s['dur']:.1f}s", flush=True)
    # Endkarte
    if not cta:
        end = Image.new("RGB", (W, H))
        top_text(end, ep["ende"], y=880, size=86)
        for _ in range(int(end_dur * FPS)):
            proc.stdin.write(end.tobytes())
    else:
        for f in range(int(end_dur * FPS)):
            lt = f / FPS
            proc.stdin.write(end_card_cta(ep["ende"], cta, lt, t0 + lt).tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"→ {out.relative_to(ROOT)} · {total:.0f} Sek.")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "teil-01")
