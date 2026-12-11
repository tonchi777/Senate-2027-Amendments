"""URL slugs for senators, shared by the register and the per-senator pages.

Surname first, so that the Cayetanos, Tulfos and Villars sort and cite apart:
Panfilo "Ping" Lacson -> lacson-panfilo, Alan Peter Cayetano -> cayetano-alan-peter.
"""
import re

_NICK = re.compile(r'["\u201c\u201d][^"\u201c\u201d]*["\u201c\u201d]|\s*\([^)]*\)')


SUFFIX = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "v"}


def split_name(full):
    clean = _NICK.sub(" ", full).strip()
    parts = [p for p in re.split(r"\s+", clean) if p]
    # a generational suffix is not a surname: "Tito Sotto III" -> sotto-tito,
    # not iii-tito-sotto
    while len(parts) > 1 and parts[-1].lower().rstrip(",") in SUFFIX:
        parts.pop()
    if len(parts) == 1:
        return parts[0], ""
    return parts[-1], " ".join(parts[:-1])


def slug(full):
    surname, given = split_name(full)
    s = f"{surname} {given}"
    s = re.sub(r"[^A-Za-z0-9 ]", "", s).lower()
    return re.sub(r"\s+", "-", s).strip("-")
