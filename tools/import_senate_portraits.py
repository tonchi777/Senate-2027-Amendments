#!/usr/bin/env python3
"""Import official Senate portraits downloaded by hand into the site.

The Senate's servers refuse automated requests, so the official photographs have to
be saved from a normal browser. This script takes that folder, matches each file to a
senator by first name or nickname, converts to a 400px JPEG and rewrites the portrait
manifest so the pages credit the Senate rather than Wikimedia.

Files are matched on the bare stem: Ping.png -> lacson-panfilo, Win.jpg ->
gatchalian-sherwin. Anything unrecognised is reported, not guessed at.

    python3 tools/import_senate_portraits.py --src ~/Downloads \\
        --img ../LagingPasulong/public/budget-2027/senators/img
"""
import argparse
import json
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "tools", "site"))
from slugs import slug  # noqa: E402

FFMPEG = os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg")

# file stem (as downloaded from the Senate site) -> senator as named in the register
NAME = {
    "alan": "Alan Peter Cayetano",
    "bam": "Bam Aquino",
    "bong": "Bong Go",
    "camille": "Camille Villar",
    "chiz": "Chiz Escudero",
    "erwin": "Erwin Tulfo",
    "imee": "Imee Marcos",
    "jinggoy": "Jinggoy Estrada",
    "joel": "Joel Villanueva",
    "jv": "JV Ejercito",
    "kiko": "Kiko Pangilinan",
    "lito": "Lito Lapid",
    "loren": "Loren Legarda",
    "mark": "Mark Villar",
    "migs": "Migz Zubiri",
    "pia": "Pia Cayetano",
    "ping": "Panfilo \"Ping\" Lacson",
    "raffy": "Raffy Tulfo",
    "risa": "Risa Hontiveros",
    "robin": "Robin Padilla",
    "tito": "Tito Sotto III",
    "win": "Sherwin \"Win\" Gatchalian",
}

CREDIT = {
    "artist": "Senate of the Philippines",
    "license": "Official portrait",
    "page": "https://www.senate.gov.ph/senators/",
    "via": "senate.gov.ph",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.expanduser("~/Downloads"))
    ap.add_argument("--img", default=os.path.join(BASE, "site", "senators", "img"))
    ap.add_argument("--json", default=os.path.join(BASE, "data", "portraits.json"))
    ap.add_argument("--width", type=int, default=400)
    a = ap.parse_args()
    os.makedirs(a.img, exist_ok=True)

    man = {}
    if os.path.exists(a.json):
        man = json.load(open(a.json, encoding="utf-8"))

    used, skipped = set(), []
    for f in sorted(os.listdir(a.src)):
        stem, ext = os.path.splitext(f)
        if ext.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
            continue
        key = stem.lower().strip()
        if key not in NAME:
            skipped.append(f)
            continue
        name = NAME[key]
        sl = slug(name)
        dest = os.path.join(a.img, sl + ".jpg")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", os.path.join(a.src, f),
                        "-vf", f"scale={a.width}:-1:flags=lanczos", "-q:v", "2",
                        "-pix_fmt", "yuvj420p", dest], check=True)
        man[name] = {"slug": sl, "file": sl + ".jpg", "source_file": f,
                     "source": "https://www.senate.gov.ph/senators/", **CREDIT}
        used.add(name)
        print(f"[ok] {f:14s} -> {sl}.jpg")

    missing = [n for n in NAME.values() if n not in used]
    json.dump(man, open(a.json, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"\n{len(used)} imported, manifest now {len(man)} senators")
    if missing:
        print("no file for: " + ", ".join(missing))
    if skipped:
        print("ignored (not in the register): " + ", ".join(skipped))


if __name__ == "__main__":
    main()
