#!/usr/bin/env python3
"""Erzeugt Start-Bilder und 9:16-Videoclips über fal.ai aus teil-XX/video-prompts.md.

Ablauf pro Clip:
  1. Start-Bild mit einem Bild-Modell (Standard: Flux Pro Ultra, 9:16)
  2. Bild-zu-Video mit einem Video-Modell (Standard: Kling, 5 Sek.)
  3. Download nach output/<teil>/

Am Ende werden alle Clips per ffmpeg zu einem stummen Rohschnitt zusammengefügt.

Auth: Der fal.ai-Key wird entweder vom Netzwerk-Proxy der Cloud-Umgebung eingesetzt
(Network secret für queue.fal.run) oder aus der Umgebungsvariable FAL_KEY gelesen.

Beispiele:
  python3 produktion/generate_videos.py teil-01 --dry-run
  python3 produktion/generate_videos.py teil-01 --only 4A 6B
  python3 produktion/generate_videos.py teil-01
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
QUEUE = "https://queue.fal.run"
IMAGE_MODEL = os.environ.get("FAL_IMAGE_MODEL", "fal-ai/flux-pro/v1.1-ultra")
VIDEO_MODEL = os.environ.get("FAL_VIDEO_MODEL", "fal-ai/kling-video/v2.1/master/image-to-video")

NEGATIVE = (
    "text overlay, subtitles, captions, logos, brand names, watermark, plastic skin, "
    "airbrushed, CGI look, extra fingers, distorted hands, warped faces, cartoon"
)

# Character-Lock aus serie/charaktere.md – wird an Start-Bild-Prompts angehängt,
# wenn der Name vorkommt, damit die Figuren in jedem Clip gleich aussehen.
LOCKS = {
    "Selin": "Selin is a 19-year-old woman with long dark wavy hair, gold hoop earrings, defined lip liner, oversized black leather jacket over a cream hoodie, olive cargo pants",
    "Karim": "Karim is a 21-year-old man with a skin fade haircut, short trimmed dark beard, plain black hoodie and black jogging pants without logos, thin silver chain, black crossbody belt bag with a small gold evil-eye charm",
    "Melis": "Melis is a 19-year-old woman with sleek straight brown hair, clean natural makeup, beige trench coat, small mini bag, french-tip nails",
    "Dragan": "Dragan is a 22-year-old man with a buzzcut, black puffer vest over a grey hoodie, plain silver ring, calm heavy-lidded eyes",
    "Cengiz": "Cengiz is a 52-year-old man with short salt-and-pepper hair, grey mustache with stubble, tired eyes with dark circles, dark wool jacket over a button-up shirt",
}
# Outfit-Abweichungen pro Folge (Teil 2 spielt nachts zu Hause).
LOCK_OVERRIDES = {
    "teil-02": {
        "Selin": "Selin is a 19-year-old woman with long messy dark wavy hair, gold hoop earrings, smudged mascara, cream hoodie, grey sweatpants, barefoot",
    },
}
IMAGE_STYLE = (
    "photorealistic cinematic still, shot on 35mm, shallow depth of field, natural skin texture, "
    "no artificial gloss, modern German urban setting, no visible brand logos, no text, subtle film grain"
)


def parse_clips(md_path: Path):
    """Liest alle Clips (ID, Start-Bild-Prompt, Video-Prompt) aus einer video-prompts.md."""
    text = md_path.read_text(encoding="utf-8")
    clips = []
    for block in re.split(r"^### ", text, flags=re.M)[1:]:
        head = block.splitlines()[0]
        m = re.match(r"Szene (\d+) \((?:Clip ([AB])|ein Clip)", head)
        if not m:
            continue
        clip_id = m.group(1) + (m.group(2) or "")
        img = re.search(r"\*\*Start-Bild-Prompt:\*\*\s*(.+)", block)
        vid = re.search(r"```\n(.+?)\n\s*```", block, flags=re.S)
        if not (img and vid):
            continue
        clips.append({
            "id": clip_id,
            "image_prompt": img.group(1).strip(),
            "video_prompt": " ".join(vid.group(1).split()),
        })
    return clips


def full_image_prompt(prompt: str, teil: str = "") -> str:
    table = {**LOCKS, **LOCK_OVERRIDES.get(teil, {})}
    locks = [desc for name, desc in table.items() if name in prompt]
    return ". ".join([prompt, IMAGE_STYLE] + locks)


def headers():
    # Ohne FAL_KEY setzt der Proxy der Cloud-Umgebung den echten Key ein.
    return {"Authorization": f"Key {os.environ.get('FAL_KEY', 'dummy')}", "Content-Type": "application/json"}


def run_fal(model: str, payload: dict, label: str, timeout_s: int = 900) -> dict:
    r = requests.post(f"{QUEUE}/{model}", headers=headers(), json=payload, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"{label}: Submit fehlgeschlagen ({r.status_code}): {r.text[:500]}")
    job = r.json()
    status_url, response_url = job["status_url"], job["response_url"]
    start = time.time()
    while True:
        s = requests.get(status_url, headers=headers(), timeout=60)
        s.raise_for_status()
        state = s.json().get("status")
        if state == "COMPLETED":
            break
        if time.time() - start > timeout_s:
            raise RuntimeError(f"{label}: Timeout nach {timeout_s}s (Status {state})")
        time.sleep(5)
    res = requests.get(response_url, headers=headers(), timeout=60)
    if res.status_code >= 400:
        raise RuntimeError(f"{label}: Ergebnis-Fehler ({res.status_code}): {res.text[:500]}")
    return res.json()


def download(url: str, dest: Path):
    with requests.get(url, stream=True, timeout=300) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)


def concat(videos, dest: Path):
    lst = dest.with_suffix(".txt")
    lst.write_text("".join(f"file '{v.resolve()}'\n" for v in videos))
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30",
         "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(dest)],
        check=True,
    )
    lst.unlink()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("teil", help="z. B. teil-01")
    ap.add_argument("--only", nargs="*", help="nur diese Clip-IDs, z. B. 4A 6B")
    ap.add_argument("--dry-run", action="store_true", help="nur Prompts anzeigen, nichts generieren")
    ap.add_argument("--force", action="store_true", help="vorhandene Clips neu generieren")
    args = ap.parse_args()

    clips = parse_clips(ROOT / args.teil / "video-prompts.md")
    if args.only:
        clips = [c for c in clips if c["id"] in args.only]
    out = ROOT / "output" / args.teil
    out.mkdir(parents=True, exist_ok=True)
    print(f"{len(clips)} Clips · Bild: {IMAGE_MODEL} · Video: {VIDEO_MODEL}")

    done, failed = [], []
    for c in clips:
        name = f"S{c['id']}"
        video_path = out / f"{name}.mp4"
        if args.dry_run:
            print(f"\n== {name} ==\nBILD:  {full_image_prompt(c['image_prompt'], args.teil)}\nVIDEO: {c['video_prompt']}")
            continue
        if video_path.exists() and not args.force:
            print(f"{name}: existiert schon, übersprungen")
            done.append(video_path)
            continue
        try:
            print(f"{name}: Start-Bild …", flush=True)
            img = run_fal(IMAGE_MODEL, {
                "prompt": full_image_prompt(c["image_prompt"], args.teil),
                "aspect_ratio": "9:16",
                "num_images": 1,
                "output_format": "jpeg",
            }, f"{name} Bild")
            img_url = img["images"][0]["url"]
            download(img_url, out / f"{name}_start.jpg")

            print(f"{name}: Video …", flush=True)
            vid = run_fal(VIDEO_MODEL, {
                "prompt": c["video_prompt"],
                "image_url": img_url,
                "duration": "5",
                "negative_prompt": NEGATIVE,
            }, f"{name} Video")
            download(vid["video"]["url"], video_path)
            (out / f"{name}.json").write_text(json.dumps({"clip": c, "image": img, "video": vid}, indent=2, ensure_ascii=False))
            print(f"{name}: fertig → {video_path.relative_to(ROOT)}", flush=True)
            done.append(video_path)
        except Exception as e:  # weiter mit dem nächsten Clip
            print(f"{name}: FEHLER – {e}", file=sys.stderr, flush=True)
            failed.append(name)

    if not args.dry_run and done:
        rough = out / f"{args.teil}_rohschnitt_ohne_ton.mp4"
        concat(sorted(done, key=lambda p: [int(x) if x.isdigit() else x for x in re.findall(r"\d+|\D+", p.stem)]), rough)
        print(f"Rohschnitt: {rough.relative_to(ROOT)}")
    if failed:
        print(f"Fehlgeschlagen: {', '.join(failed)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
