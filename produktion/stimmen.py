#!/usr/bin/env python3
"""Erzeugt alle Dialogzeilen aus teil-XX/voiceover-elevenlabs.md mit der ElevenLabs-API.

Auth: Header xi-api-key, wird vom Proxy der Cloud-Umgebung eingesetzt (Network secret für
api.elevenlabs.io) oder aus der Umgebungsvariable ELEVENLABS_API_KEY gelesen.

Stimmen pro Figur stehen in produktion/stimmen.json ({"Selin": "<voice_id>", ...}).
  python3 produktion/stimmen.py --voices          # verfügbare Stimmen auflisten
  python3 produktion/stimmen.py teil-01           # alle Zeilen erzeugen → output/teil-01/audio/
  python3 produktion/stimmen.py teil-01 --only S5A_Selin_01.mp3
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.elevenlabs.io/v1"
CONFIG = ROOT / "produktion" / "stimmen.json"
# Stability aus serie/charaktere.md (v3 kennt nur 0.0 kreativ / 0.5 natürlich / 1.0 robust)
SETTINGS = {
    "Selin": (0.45, 0.75, 0.40), "Karim": (0.35, 0.75, 0.45), "Melis": (0.30, 0.75, 0.50),
    "Dragan": (0.65, 0.80, 0.15), "Cengiz": (0.60, 0.75, 0.25),
    # Serie 2 „16 BARS“
    "Mo": (0.45, 0.80, 0.35), "Hakan": (0.60, 0.85, 0.20), "Tarek": (0.30, 0.80, 0.55),
    "Jonas": (0.50, 0.80, 0.25), "Vito": (0.55, 0.85, 0.30),
    "Ilyas": (0.55, 0.85, 0.20), "Rashid": (0.60, 0.85, 0.20), "Emre": (0.30, 0.80, 0.50),
}


def headers():
    return {"xi-api-key": os.environ.get("ELEVENLABS_API_KEY", "dummy"), "Content-Type": "application/json"}


def parse(md: str):
    """[(figur, dateiname, text)] aus den Tabellen unter '## FIGUR'."""
    lines, who = [], None
    for ln in md.splitlines():
        h = re.match(r"^## ([A-ZÄÖÜ]+)\s*$", ln)
        if h:
            who = h.group(1).capitalize()
            continue
        row = re.match(r"^\| `([^`]+\.mp3)` \| `(.+)` \|$", ln)
        if row and who:
            lines.append((who, row.group(1), row.group(2)))
    return lines


def tts(voice_id, text, who, model):
    stab, sim, style = SETTINGS.get(who, (0.5, 0.75, 0.3))
    if model == "eleven_v3":
        stab = 0.0 if stab < 0.4 else 0.5
    else:
        text = re.sub(r"\[[^\]]*\]\s*", "", text)  # ältere Modelle würden Tags vorlesen
    body = {"text": text, "model_id": model,
            "voice_settings": {"stability": stab, "similarity_boost": sim, "style": style}}
    r = requests.post(f"{API}/text-to-speech/{voice_id}?output_format=mp3_44100_128",
                      headers=headers(), json=body, timeout=120)
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:400]}")
    return r.content


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("teil", nargs="?")
    ap.add_argument("--voices", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--model", default="eleven_v3")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    if args.voices:
        r = requests.get(f"{API}/voices", headers=headers(), timeout=60)
        r.raise_for_status()
        for v in r.json()["voices"]:
            labels = v.get("labels") or {}
            print(v["voice_id"], "|", v["name"], "|", labels.get("gender"), labels.get("age"),
                  labels.get("accent"), labels.get("description"))
        return

    voices = json.loads(CONFIG.read_text())
    out = ROOT / "output" / args.teil / "audio"
    out.mkdir(parents=True, exist_ok=True)
    failed = []
    for who, fname, text in parse((ROOT / args.teil / "voiceover-elevenlabs.md").read_text(encoding="utf-8")):
        if args.only and fname not in args.only:
            continue
        dest = out / fname
        if dest.exists() and not args.force:
            continue
        try:
            dest.write_bytes(tts(voices[who], text, who, args.model))
            print(f"{fname}: fertig", flush=True)
        except Exception as e:
            print(f"{fname}: FEHLER – {e}", file=sys.stderr, flush=True)
            failed.append(fname)
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
