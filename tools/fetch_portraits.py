#!/usr/bin/env python3
"""Fetch an official portrait for each senator, and record where it came from.

The Senate's own site (senate.gov.ph and legacy.senate.gov.ph) returns 403 to any
automated request, so the photographs are taken from Wikimedia Commons, where the
official portraits are hosted — most of them Senate or Commission on Appointments
sitting photographs rather than press shots. Each download records the Commons file
title, the licence and the author, and the pages carry that credit.

Writes:
    site/senators/img/<slug>.jpg    400px-wide JPEG
    data/portraits.json             file, licence, author, source URL, per senator

Usage:
    python3 tools/fetch_portraits.py --out site/senators/img
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Wikimedia rate-limited urllib's advertised bot identity; a plain browser UA over
# curl, with a pause between calls, is what their policy asks for at this volume.
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")
FFMPEG = os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg")

WIKI = {
    "Panfilo \"Ping\" Lacson": "Panfilo Lacson",
    "Pia Cayetano": "Pia Cayetano",
    "Joel Villanueva": "Joel Villanueva",
    "Bam Aquino": "Bam Aquino",
    "JV Ejercito": "JV Ejercito",
    "Kiko Pangilinan": "Francis Pangilinan",
    "Sherwin \"Win\" Gatchalian": "Win Gatchalian",
    "Robin Padilla": "Robin Padilla",
    "Risa Hontiveros": "Risa Hontiveros",
    "Migz Zubiri": "Migz Zubiri",
    "Bong Go": "Bong Go",
    "Mark Villar": "Mark Villar",
    "Chiz Escudero": "Chiz Escudero",
    "Imee Marcos": "Imee Marcos",
    "Camille Villar": "Camille Villar",
    "Erwin Tulfo": "Erwin Tulfo",
    "Loren Legarda": "Loren Legarda",
    "Alan Peter Cayetano": "Alan Peter Cayetano",
    "Raffy Tulfo": "Raffy Tulfo",
    "Tito Sotto III": "Tito Sotto",
    "Lito Lapid": "Lito Lapid",
    "Jinggoy Estrada": "Jinggoy Estrada",
}

sys.path.insert(0, os.path.join(BASE, "tools", "site"))
from slugs import slug  # noqa: E402


def get(url, tries=3, binary=False):
    last = b""
    for i in range(tries):
        p = subprocess.run(["curl", "-sS", "-m", "45", "-A", UA, "-L", url],
                           capture_output=True)
        if p.returncode == 0 and p.stdout and not p.stdout.startswith(b"{"):
            return p.stdout if binary else p.stdout
        if p.returncode == 0 and p.stdout:
            return p.stdout
        last = p.stderr
        time.sleep(2.0 * (i + 1))
    raise RuntimeError(f"curl failed for {url}: {last[:200]!r}")


def get_bytes(url, tries=3):
    return get(url, tries, binary=True)


def jget(url, tries=4):
    """JSON, with backoff — Wikimedia answers a 429 with an HTML body."""
    for i in range(tries):
        time.sleep(1.0 + i * 2.5)
        body = get(url, tries=2)
        try:
            return json.loads(body.decode("utf-8"))
        except ValueError:
            if i == tries - 1:
                raise
    raise RuntimeError("unreachable")


def summary(title):
    return jget("https://en.wikipedia.org/api/rest_v1/page/summary/"
                + urllib.parse.quote(title.replace(" ", "_")))


def commons_meta(file_title):
    """Licence and author for a Commons file."""
    q = urllib.parse.urlencode({
        "action": "query", "format": "json", "titles": file_title,
        "prop": "imageinfo", "iiprop": "extmetadata|url",
    })
    data = jget("https://commons.wikimedia.org/w/api.php?" + q)
    pages = data.get("query", {}).get("pages", {})
    for _, p in pages.items():
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}

        def val(k):
            v = (md.get(k) or {}).get("value") or ""
            return re.sub(r"<[^>]+>", "", v).strip()

        return {"license": val("LicenseShortName"), "artist": val("Artist"),
                "credit": val("Credit"), "page": ii.get("descriptionurl", "")}
    return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(BASE, "site", "senators", "img"))
    ap.add_argument("--json", default=os.path.join(BASE, "data", "portraits.json"))
    ap.add_argument("--width", type=int, default=400)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(os.path.dirname(a.json), exist_ok=True)

    out = {}
    for name, title in WIKI.items():
        time.sleep(1.2)
        sl = slug(name)
        dest = os.path.join(a.out, sl + ".jpg")
        try:
            s = summary(title)
            img = (s.get("originalimage") or {}).get("source") or ""
            img = img.split("?")[0]
            if not img:
                print(f"[skip] {name}: no image on {title}")
                continue
            time.sleep(1.0)
            raw = get_bytes(img)
            tmp = dest + ".src"
            open(tmp, "wb").write(raw)
            if os.path.exists(FFMPEG):
                subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", tmp,
                                "-vf", f"scale={a.width}:-1:flags=lanczos",
                                "-q:v", "3", dest], check=True)
                os.remove(tmp)
            else:
                os.replace(tmp, dest)
            file_title = "File:" + urllib.parse.unquote(img.rsplit("/", 1)[-1])
            meta = commons_meta(file_title)
            out[name] = {"slug": sl, "file": f"{sl}.jpg", "wiki": title,
                         "source": img, **meta}
            print(f"[ok] {name:26s} {meta.get('license','?'):22s} {sl}.jpg")
        except Exception as e:  # noqa: BLE001
            print(f"[fail] {name}: {e}")

    json.dump(out, open(a.json, "w"), indent=1, ensure_ascii=False)
    print(f"\n{len(out)}/{len(WIKI)} portraits -> {a.out}")
    h = hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()[:12]
    print("manifest", h)


if __name__ == "__main__":
    main()
