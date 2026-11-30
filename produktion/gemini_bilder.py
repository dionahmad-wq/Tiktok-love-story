#!/usr/bin/env python3
"""Erzeugt die Bilder aus teil-XX/bild-prompts.md mit Gemini (Google AI Studio API).

1. Zuerst die Porträts (Selin, Karim, Melis, Dragan) → output/<teil>/bilder/portrait_<name>.png
2. Dann die Szenenbilder. Die Porträts der Figuren in der Szene werden als Referenz
   mitgeschickt, damit die Gesichter in jedem Bild gleich bleiben.

Auth: Header x-goog-api-key. Wird vom Proxy der Cloud-Umgebung eingesetzt (Network secret
für generativelanguage.googleapis.com) oder aus der Umgebungsvariable GEMINI_API_KEY gelesen.

  python3 produktion/gemini_bilder.py teil-01 --nur-portraits
  python3 produktion/gemini_bilder.py teil-01 --only 1A 4A
  python3 produktion/gemini_bilder.py teil-01            # alles, vorhandene Bilder werden übersprungen
"""
import argparse
import base64
import os
import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
MODEL = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

# Welche Figuren in welchem Szenenbild vorkommen (für die Gesichts-Referenzen)
CAST = {
    "teil-01": {
        "1A": ["Melis", "Selin"], "1B": ["Selin"], "2A": ["Karim", "Selin", "Melis"], "2B": ["Dragan", "Karim"],
        "3": ["Selin"], "4A": ["Selin"], "4B": ["Selin", "Karim", "Dragan"], "5A": ["Melis", "Selin"],
        "5B": ["Karim", "Selin", "Melis"], "6A": ["Selin", "Karim"], "6B": ["Selin", "Karim"],
        "7A": ["Dragan"], "7B": ["Dragan"],
    },
}
WHO = {
    "Selin": "the young woman with long dark wavy hair and gold hoop earrings",
    "Karim": "the young man with the skin fade and trimmed beard",
    "Melis": "the young woman with sleek straight brown hair and the beige trench coat",
    "Dragan": "the young man with the buzzcut and the black puffer vest",
    "Cengiz": "the older man with salt-and-pepper hair and a mustache",
}


def parse(md: str):
    """Liefert {id: prompt} für alle '### <id>'-Abschnitte mit Codeblock."""
    out = {}
    for block in re.split(r"^### ", md, flags=re.M)[1:]:
        head = block.splitlines()[0].strip()
        code = re.search(r"```\n(.+?)\n```", block, flags=re.S)
        if code:
            out[head] = " ".join(code.group(1).split())
    return out


def generate(prompt: str, refs, dest: Path):
    parts = [{"text": prompt}]
    for p in refs:
        parts.append({"inline_data": {"mime_type": "image/png", "data": base64.b64encode(p.read_bytes()).decode()}})
    body = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}},
    }
    headers = {"x-goog-api-key": os.environ.get("GEMINI_API_KEY", "dummy"), "Content-Type": "application/json"}
    r = requests.post(URL, headers=headers, json=body, timeout=180)
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:600]}")
    data = r.json()
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline:
                dest.write_bytes(base64.b64decode(inline["data"]))
                return
    raise RuntimeError(f"Kein Bild in der Antwort: {str(data)[:600]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("teil")
    ap.add_argument("--nur-portraits", action="store_true")
    ap.add_argument("--only", nargs="*", help="nur diese IDs, z. B. Selin 1A 4A")
    ap.add_argument("--force", action="store_true", help="vorhandene Bilder neu erzeugen")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    prompts = parse((ROOT / args.teil / "bild-prompts.md").read_text(encoding="utf-8"))
    out = ROOT / "output" / args.teil / "bilder"
    out.mkdir(parents=True, exist_ok=True)
    portraits = {k: v for k, v in prompts.items() if k in WHO}
    scenes = {k: v for k, v in prompts.items() if k not in WHO}
    cast = CAST.get(args.teil, {})

    jobs = []
    for name, prompt in portraits.items():
        jobs.append((name, prompt, [], out / f"portrait_{name}.png"))
    if not args.nur_portraits:
        for sid, prompt in scenes.items():
            people = cast.get(sid, [])
            refs = [out / f"portrait_{n}.png" for n in people]
            if people:
                mapping = "; ".join(f"reference image {i + 1} shows {WHO[n]}" for i, n in enumerate(people))
                prompt = (f"Use the attached reference portraits to keep the faces identical ({mapping}). "
                          f"Keep their faces, hair and outfits exactly as in the references. {prompt}")
            jobs.append((sid, prompt, refs, out / f"{sid}.png"))
    if args.only:
        jobs = [j for j in jobs if j[0] in args.only]

    failed = []
    for jid, prompt, refs, dest in jobs:
        if args.dry_run:
            print(f"\n== {jid} → {dest.name} (Referenzen: {[r.name for r in refs]})\n{prompt}")
            continue
        if dest.exists() and not args.force:
            print(f"{jid}: existiert schon, übersprungen")
            continue
        missing = [r.name for r in refs if not r.exists()]
        if missing:
            print(f"{jid}: übersprungen, Porträt fehlt: {missing}", file=sys.stderr)
            failed.append(jid)
            continue
        try:
            print(f"{jid}: generiere …", flush=True)
            generate(prompt, refs, dest)
            print(f"{jid}: fertig → {dest.relative_to(ROOT)}", flush=True)
        except Exception as e:
            print(f"{jid}: FEHLER – {e}", file=sys.stderr, flush=True)
            failed.append(jid)
    if failed:
        print(f"Nicht fertig: {', '.join(failed)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
