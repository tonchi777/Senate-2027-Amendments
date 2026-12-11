#!/usr/bin/env python3
"""Try to put a senator's name on the projects the Senate inserted at the floor.

The two records do different things. The transcript says *who asked for how much,
where* — "P300 million for the construction of the lake water impounding area in
Santa Rita, Cabiao, Nueva Ecija". The third-reading annexes say *which projects
went in* — 1,908 lines at the floor stage, with place, office and amount, and no
senator column. Neither can produce an attribution alone.

The join is made on the only evidence both carry: a place name and an amount, with
three constraints, each of which was added because without it the matcher produced
nonsense:

  1. the token must come from what the senator SAID, not from a label written for
     this register;
  2. the token must appear in the project's own name, and it must be specific —
     "Center", "Regional", "General" and "Development" are not places;
  3. the project line must belong to the agency the senator was talking about
     (DPWH lines for a DPWH amendment, HFEP lines for a hospital, and so on).

An attribution is recorded only when every line in the cluster carries the token
and the cluster's total equals the amount spoken, to the peso. Everything else is
reported unattributed. That is deliberate: a ₱80M project is a common size, so an
amount on its own is not evidence, and a place on its own is not attribution.

    python3 tools/attribute_projects.py --out data/project_attribution.csv
"""
import argparse
import collections
import csv
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGINS = os.path.expanduser(
    "~/Github/LagingPasulong/public/budget-2027/data/senate_3rd_project_origins.csv")
PLACES = os.path.expanduser(
    "~/Github/budget-2027-ocr/reference/geography/places.csv")

# agency named in the transcript -> project layers it can land in
AGENCY_LAYERS = [
    ("DPWH", {"DPWH"}),
    ("DOH", {"HFEP"}),
    ("DepEd", {"DepEd"}),
    ("NIA", {"NIA"}),
    ("DA-BFAR", {"FMR"}),
    ("DA", {"FMR"}),
    ("BFAR", {"FMR"}),
]

STOP = {
    "the", "and", "for", "of", "in", "at", "to", "a", "an", "on", "by", "with",
    "construction", "improvement", "rehabilitation", "various", "projects", "project",
    "under", "program", "programme", "additional", "fund", "funds", "into", "from",
    "million", "billion", "pesos", "milyon", "senator", "president", "that", "this",
    "shall", "used", "support", "local", "government", "unit", "units", "center",
    "centre", "regional", "general", "public", "national", "development", "office",
    "building", "buildings", "facilities", "facility", "services", "programs",
    "acceleration", "strengthening", "improvement", "modernization", "capability",
    "capacity", "activities", "activity", "purchase", "procurement", "addition",
}


def load_places(path):
    """City, municipality and province names only — barangays are too fine to
    corroborate anything on their own."""
    out = {}
    if not os.path.exists(path):
        return out
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if r["LEVEL"] not in ("City", "Mun", "Prov"):
            continue
        key = r["NAME"].lower().replace("city of ", "").replace(" city", "").strip()
        if len(key) < 5:
            continue
        out[key] = (r["PROVINCE"] or r["NAME"] or "").lower()
    return out


def norm(s):
    s = re.sub(r"[\u2018\u2019\u201c\u201d]", "'", s or "")
    return re.sub(r"\s+", " ", s).strip()


def place_tokens(text):
    """Capitalised words and two-word phrases from what was said, minus the
    vocabulary that every budget line shares."""
    t = re.sub(r"[^A-Za-z0-9\- ]", " ", text or "")
    words = t.split()
    out = []
    for i, w in enumerate(words):
        if len(w) < 5 or w.lower() in STOP or not w[0].isupper():
            continue
        out.append(w)
        if i + 1 < len(words) and words[i + 1][0].isupper() \
                and len(words[i + 1]) >= 4 and words[i + 1].lower() not in STOP:
            out.append(f"{w} {words[i + 1]}")
    return out


def subset_sum(pool, target, k=4):
    """Exact subset of the pool that adds to the target, or None."""
    pool = sorted(pool, key=lambda x: -x["amount"])
    if not pool or target <= 0 or len(pool) > 30:
        return None
    suffix = [0] * (len(pool) + 1)
    for i in range(len(pool) - 1, -1, -1):
        suffix[i] = suffix[i + 1] + pool[i]["amount"]
    nodes = [0]

    def dfs(start, left, picked):
        nodes[0] += 1
        if nodes[0] > 40_000:
            raise TimeoutError
        if left == 0:
            return list(picked)
        if len(picked) >= k or start >= len(pool) or suffix[start] < left:
            return None
        for i in range(start, len(pool)):
            a = pool[i]["amount"]
            if a > left:
                continue
            picked.append(pool[i])
            got = dfs(i + 1, left - a, picked)
            picked.pop()
            if got:
                return got
        return None

    try:
        return dfs(0, target, [])
    except TimeoutError:
        return None


def layers_for(agency):
    for key, layers in AGENCY_LAYERS:
        if key.lower() in (agency or "").lower():
            return layers
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--origins", default=ORIGINS)
    ap.add_argument("--register", default=os.path.join(BASE, "amendments.csv"))
    ap.add_argument("--places", default=PLACES)
    ap.add_argument("--out", default=os.path.join(BASE, "data", "project_attribution.csv"))
    a = ap.parse_args()

    if not os.path.exists(a.origins):
        sys.exit(f"missing {a.origins}")

    lines = []
    for i, r in enumerate(csv.DictReader(open(a.origins, encoding="utf-8"))):
        if r["ORIGIN"] != "Senate insertion" or r["STAGE"] != "floor":
            continue
        try:
            amt = int(float(r["SENATE"]))
        except (TypeError, ValueError):
            continue
        if amt <= 0:
            continue
        name = norm(r["PROJECT"] or r["SENATE_NAME"])
        lines.append({"id": i, "layer": r["LAYER"], "region": r["REGION"],
                      "office": r["OFFICE"], "name": name, "amount": amt,
                      "name_l": name.lower(),
                      "context_l": norm(f"{r['OFFICE']} {r['REGION']}").lower()})

    by_id = {ln["id"]: ln for ln in lines}
    places = load_places(a.places)
    reg = [r for r in csv.DictReader(open(a.register, encoding="utf-8")) if r["amount_php"]]
    for r in reg:
        r["amount"] = int(r["amount_php"])

    attributed = {}
    results = []
    for r in sorted(reg, key=lambda x: -x["amount"]):
        layers = layers_for(r["agency"])
        # an agency the project file does not cover cannot be matched at all:
        # DSWD, CHED, TESDA, DA's program funds, DOTr and the rest are simply
        # not in the five annex layers, so searching the whole file only
        # produces coincidences.
        if layers is None:
            results.append({"senator": r["senator"], "item": r["item"], "amount": r["amount"],
                            "method": "no layer", "basis": "", "lines": 0, "matched_php": 0})
            continue
        pool_lines = [ln for ln in lines if ln["layer"] in layers]
        if not pool_lines:
            results.append({"senator": r["senator"], "item": r["item"], "amount": r["amount"],
                            "method": "no layer", "basis": "", "lines": 0, "matched_php": 0})
            continue

        best = None
        for tok in sorted(set(place_tokens(r["quote"])), key=len, reverse=True):
            tl = tok.lower()
            if places and tl not in places:
                continue
            cand = [ln for ln in pool_lines if tl in ln["name_l"]]
            if not cand or len(cand) > 40:
                continue
            if places:
                prov = places[tl]
                same = [ln for ln in cand
                        if prov and (prov in ln["context_l"]
                                     or any(w in prov for w in ln["context_l"].split()))]
                if same:
                    cand = same
            total = sum(ln["amount"] for ln in cand)
            if total == r["amount"]:
                best = ("cluster", tok, cand, total)
                break
            one = [ln for ln in cand if ln["amount"] == r["amount"]]
            if one:
                best = ("single", tok, one[:1], r["amount"])
                break
            sub = subset_sum(cand, r["amount"]) if len(cand) <= 8 else None
            if sub:
                best = ("subset", tok, sub, sum(x["amount"] for x in sub))
                break

        if not best:
            results.append({"senator": r["senator"], "item": r["item"], "amount": r["amount"],
                            "method": "no match", "basis": "", "lines": 0, "matched_php": 0})
            continue
        kind, tok, picked, total = best
        for ln in picked:
            attributed.setdefault(ln["id"], (r["senator"], tok, r["quote"], kind))
        results.append({"senator": r["senator"], "item": r["item"], "amount": r["amount"],
                        "method": kind, "basis": tok, "lines": len(picked),
                        "matched_php": total})

    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["layer", "region", "office", "project", "amount_php", "senator",
                    "basis_token", "method", "confidence", "quote"])
        for ln in sorted(lines, key=lambda x: (x["layer"], x["region"], -x["amount"])):
            if ln["id"] in attributed:
                sen, tok, quote, kind = attributed[ln["id"]]
                w.writerow([ln["layer"], ln["region"], ln["office"], ln["name"], ln["amount"],
                            sen, tok, kind, "candidate: place + exact amount", quote])
            else:
                w.writerow([ln["layer"], ln["region"], ln["office"], ln["name"], ln["amount"],
                            "", "", "", "unattributed", ""])

    total_php = sum(ln["amount"] for ln in lines)
    got = len(attributed)
    got_php = sum(ln["amount"] for ln in lines if ln["id"] in attributed)
    print(f"floor insertions: {len(lines):,} lines, PHP {total_php:,}")
    print(f"attributed:       {got:,} lines ({got/len(lines):.1%}), "
          f"PHP {got_php:,} ({got_php/total_php:.1%})")
    print(f"register rows matched: {sum(1 for x in results if x['method'] not in ('no match', 'no layer'))}"
          f" of {len(reg)}")
    print(f"wrote {a.out}")
    with open(os.path.join(BASE, "data", "attribution_summary.json"), "w") as f:
        json.dump({"floor_lines": len(lines), "floor_php": total_php,
                   "attributed_lines": got, "attributed_php": got_php,
                   "rows": results}, f, indent=1)


if __name__ == "__main__":
    main()
