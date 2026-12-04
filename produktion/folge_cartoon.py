#!/usr/bin/env python3
"""Baut eine komplette Cartoon-Folge mit Stimmen:
  1. Stimmen pro Zeile mit Piper (freie deutsche Stimmen, offline) + Stimm-Effekte
  2. Lippensynchronisation: Mundöffnung folgt der Lautstärke der Stimme, Bild für Bild
  3. Zeichnen aller Szenen (Figuren, Hintergründe, Kamera, Untertitel)
  4. Sounddesign: Spannungs-Drone, Handy-Vibration, Nachrichten-Ping, Herzschlag, Bass-Hit
  5. Mischen und Export als 9:16-MP4

  python3 produktion/folge_cartoon.py teil-01
"""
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
        d.text((x0 + 150, y0 + 120), "02:14", font=ImageFont.truetype(C.FONT_B, 110), fill=(255, 255, 255))
        d.rounded_rectangle([x0 + 50, y0 + 330, x0 + 510, y0 + 520], 30, fill=(245, 245, 248))
        d.text((x0 + 80, y0 + 350), notify[0], font=ImageFont.truetype(C.FONT_B, 48), fill=(20, 20, 24))
        d.text((x0 + 80, y0 + 420), notify[1], font=ImageFont.truetype(C.FONT_B, 34), fill=(90, 90, 100))
        d.ellipse([x0 + 420, y0 + 360, x0 + 480, y0 + 420], fill=(230, 40, 60))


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


def lerp(a, b, k):
    return a + (b - a) * k


def build(teil):
    ep = {"teil-01": teil01}[teil]()
    work = ROOT / "output" / teil / "cartoon"
    work.mkdir(parents=True, exist_ok=True)

    # 1. Stimmen + Zeitplan
    shots = ep["shots"]
    for i, s in enumerate(shots):
        if "line" in s:
            spk, text, fx = s["line"]
            print(f"Stimme {i + 1:02d}: {spk}: {text}", flush=True)
            s["audio"] = make_line(work, i, spk, text, fx)
            s["env"] = envelope(s["audio"])
            s["start"] = s.get("pre", 0.25)
            s["dur"] = s["start"] + len(s["audio"]) / SR + s.get("post", 0.4)
    total = sum(s["dur"] for s in shots) + 2.4  # + Endkarte

    # 2. Ton mischen
    mix = np.zeros(int(SR * (total + 0.5)), dtype=np.float32)
    t0 = 0.0
    for s in shots:
        a = int(t0 * SR)
        n = int(s["dur"] * SR)
        mix[a:a + n] += drone(s["dur"], s.get("drone", 1.0))[:n]
        if "audio" in s:
            st = int((t0 + s["start"]) * SR)
            mix[st:st + len(s["audio"])] += s["audio"]
        for at, kind in s.get("sfx", []):
            snd = {"buzz": sfx_buzz(1.0), "ping": sfx_ping(), "heart": sfx_heartbeat(s["dur"])}[kind]
            st = int((t0 + at) * SR)
            mix[st:st + len(snd)] += snd[:len(mix) - st]
        t0 += s["dur"]
    hit = sfx_hit()
    mix[int(t0 * SR):int(t0 * SR) + len(hit)] += hit[:len(mix) - int(t0 * SR)]
    mix = np.clip(mix / max(1.0, np.max(np.abs(mix)) / 0.95), -1, 1)
    wav = work / "ton.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    # 3. Bilder rendern
    out = ROOT / "folgen" / f"{teil}_cartoon.mp4"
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
        speaker, text, fx = s.get("line", (None, "", None))
        for f in range(frames):
            lt, t = f / FPS, t0 + f / FPS
            k = lt / s["dur"]
            if s.get("phone_closeup"):
                frame = Image.new("RGB", (W, H))
                phone_closeup(frame, lt, s["phone_closeup"])
            else:
                frame = bg.copy()
                zoom = 1 + s.get("push", 0.06) * k
                d = ImageDraw.Draw(frame)
                if s.get("table"):
                    C.shisha_table(d, W / 2 + 120, 1330)
                for a in s["actors"]:
                    x, y, r = lerp(a["x"], a.get("x_to", a["x"]), k), lerp(a["y"], a.get("y_to", a["y"]), k), lerp(a["r"], a.get("r_to", a["r"]), k)
                    talk = 0.0
                    if a["name"] == speaker and fx not in ("phone", "thought"):
                        idx = int((lt - s["start"]) * FPS)
                        if 0 <= idx < len(s["env"]):
                            talk = float(s["env"][idx])
                    X, Y = W / 2 + (x - W / 2) * zoom, H / 2 + (y - H / 2) * zoom
                    C.draw_char(frame, a["name"], X, Y, r * zoom, t, talk=talk, mood=a.get("mood", "neutral"),
                                gaze=a.get("gaze", (0, 0)), blink=C.blinking(t, a["name"]), phone=a.get("phone", False),
                                point=a.get("point", False), phone_ear=a.get("phone_ear", False), tear=a.get("tear", False))
                    if s.get("smoke"):
                        smoke(frame, t, X, Y - r * zoom * 0.2, r * zoom)
                if s.get("shake"):
                    frame = frame.transform(frame.size, Image.AFFINE, (1, 0, int(8 * math.sin(t * 23)), 0, 1, int(6 * math.cos(t * 19))))
            if text and lt >= s.get("start", 0) - 0.05:
                C.caption(frame, s.get("label", speaker), text)
            if si < ep.get("hook_shots", 0):
                top_text(frame, ep["hook"])
            proc.stdin.write(frame.tobytes())
        t0 += s["dur"]
        print(f"Szene-Bild {si + 1:02d}/{len(shots)} · {s['dur']:.1f}s", flush=True)
    # Endkarte
    end = Image.new("RGB", (W, H))
    top_text(end, ep["ende"], y=880, size=86)
    for _ in range(int(2.4 * FPS)):
        proc.stdin.write(end.tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"→ {out.relative_to(ROOT)} · {total:.0f} Sek.")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "teil-01")
