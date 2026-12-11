#!/usr/bin/env python3
"""Normalize HIGH-CONFIDENCE ASR errors in the Senate Session 28 transcript.

Rules are limited to (a) senator and officer names verified against the
20th-Congress roster, (b) House/Senate budget terminology that the ASR mangles
in a consistent way, and (c) nothing else. Program names and figures stay as
the ASR left them: a wrong amount is a factual error, and a silently repaired
one is worse than a visibly uncertain one.

Every rule prints a hit count, so a rule that never fires can be deleted and a
rule that fires unexpectedly can be inspected. Idempotent: safe to re-run.
"""
import re
import sys

FILES = [
    "SENATE_S28_transcript_2026-12-07.md",
    "SENATE_S28_transcript_2026-12-07.srt",
]

# (pattern, replacement, label)
RULES = [
    # --- Senate officers ---
    (r"\b(?:wynne?|wyn) gach?e?l?i?an\b", "Gatchalian", "SP Gatchalian"),
    (r"\bgach?elia?n\b", "Gatchalian", "Gatchalian variants"),
    (r"\bgachelyan\b", "Gatchalian", "Gachelyan->Gatchalian"),
    (r"\b(?:j\.?\s?b\.?|j\.?\s?v\.?)\s?(?:h?ercito|aracito|harris ito|archie|ercito|ejercito)\b",
     "JV Ejercito", "Finance chair JV Ejercito"),
    (r"\b(?:javier|javi?er)\s?sito\b", "JV Ejercito", "Javier Sito->JV Ejercito"),
    (r"\bmig(?:z|s)?\s?(?:subiri|zubiri)\b", "Migz Zubiri", "Majority Leader Zubiri"),
    (r"\bsubiri\b", "Zubiri", "Subiri->Zubiri"),
    # --- Senators ---
    (r"\b(?:ba\s?makinos?|bamakino|babaquino|bam\s?aquino)\b", "Bam Aquino", "Bam Aquino variants"),
    (r"\bpanfilo\s?(?:ping[\s-]?)?(?:lakson|lason|lacson)\b", "Panfilo \"Ping\" Lacson", "Lacson"),
    (r"\bping[\s-]?lakson\b", "Ping Lacson", "Ping Lacson"),
    (r"\bping\s?lason\b", "Ping Lacson", "Ping Lason->Ping Lacson"),
    (r"\b(?:riz|risa|riza)\s?(?:a?nti?beros|honteveros|hontiveros|antiveros)\b",
     "Risa Hontiveros", "Hontiveros variants"),
    (r"\bantiberos\b|\bantiveros\b", "Hontiveros", "Antiberos->Hontiveros"),
    (r"\bpia\s?(?:caytan|caetano|kayetano|cayetano)\b", "Pia Cayetano", "Pia Cayetano"),
    (r"\bchristopher\s?bongo\b", "Christopher \"Bong\" Go", "Bongo->Bong Go"),
    (r"\bsenator bongo\b", "Senator Bong Go", "Senator Bongo->Bong Go"),
    (r"\b(?:aim?ee|imee)\s?marcos\b", "Imee Marcos", "Imee Marcos"),
    (r"\b(?:gingo|jinggoy)\s?estrada\b", "Jinggoy Estrada", "Jinggoy Estrada"),
    (r"\berwin\s?tulpo\b", "Erwin Tulfo", "Tulpo->Tulfo"),
    (r"\btool for irwin\b", "Tulfo, Erwin", "roll-call Tulfo Erwin"),
    (r"\b(?:tool for|tulfo,?)\s?raff?i\b", "Tulfo, Raffy", "roll-call Tulfo Raffy"),
    (r"\bsoto\s?(?:the\s?id|iii)\b", "Sotto III", "roll-call Sotto III"),
    (r"\b(?:villar\s?camil|camille\s?villar)\b", "Camille Villar", "Camille Villar"),
    (r"\b(?:villar\s?marc|mark\s?villar)\b", "Mark Villar", "Mark Villar"),
    (r"\bde\s?la\s?rosa\b", "dela Rosa", "dela Rosa"),
    (r"\bj\.?\s?v\.?\s?hercito\b", "JV Ejercito", "JV Hercito->JV Ejercito"),
    # --- Documents and terminology ---
    (r"\bHGAP\b", "HGAB", "HGAP->HGAB"),
    (r"\bGAAP\b", "GAB", "GAAP->GAB"),
    (r"\bDPWS\b", "DPWH", "DPWS->DPWH"),
    (r"\bDOLES\b", "DOLE", "DOLES->DOLE"),
    (r"\bHouse Bill No\.? 108558\b", "House Bill No. 10858", "HB number"),
    (r"\b108558\b", "10858", "HB number"),
    (r"\bUAQTE\b", "UAQTE", "UAQTE (no-op, keeps the token visible)"),
]


def main():
    total = 0
    for path in FILES:
        try:
            txt = open(path, encoding="utf-8").read()
        except FileNotFoundError:
            print(f"missing {path}"); continue
        orig = txt
        print(f"== {path}")
        for pat, rep, label in RULES:
            txt, n = re.subn(pat, rep, txt, flags=re.I)
            if n:
                print(f"  {n:4d}  {label}")
                total += n
        if txt != orig:
            open(path, "w", encoding="utf-8").write(txt)
            print(f"  -> written ({len(orig)} -> {len(txt)} chars)")
        else:
            print("  -> unchanged")
    print(f"DONE, {total} substitutions")


if __name__ == "__main__":
    sys.exit(main())
