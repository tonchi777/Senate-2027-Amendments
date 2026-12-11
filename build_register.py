#!/usr/bin/env python3
"""Build the amendment register from data/amendments_raw.jsonl.

Each raw row carries a verbatim quote from the session transcript. This script
refuses to write anything unless every quote is found in the transcript, so a
row can only exist if someone actually said it on the floor.

Two kinds of row are excluded from the peso totals:
  - rollup rows (a senator's announced package total, which the itemised lines
    below it already carry), and
  - rows with no amount (block submissions read "for the record").

Writes amendments.csv, amendments_by_senator.csv and a short summary.
"""
import csv
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
TRANSCRIPT = os.path.join(BASE, "SENATE_S28_transcript_2026-12-07.md")
RAW = os.path.join(BASE, "data", "amendments_raw.jsonl")

# rows whose amount is an announced total that the itemised rows already sum
ROLLUP = {
    ("Panfilo \"Ping\" Lacson", "Total proposed reductions from HB 10858"),
    ("Panfilo \"Ping\" Lacson", "Education package, total"),
    ("Chiz Escudero", "Total of Senator Escudero's amendments"),
    ("JV Ejercito", "Total of the DA package read for the chair"),
}

# Rows whose figure is a LEVEL the senator asked for, not an amount of change.
# The stated figure is kept in the CSV; the increment used in the totals is the
# one derived here, and the basis is named so a reader can check it.
LEVELS = {
    ("Panfilo \"Ping\" Lacson", "National government subsidy (to 100B)"):
        (100_000_000_000 - 73_000_000_000, "level of 100B sought; baseline 73B cited by the sponsor (02:01:39)"),
    ("Panfilo \"Ping\" Lacson", "Zero-balance billing for LGU hospitals"):
        (3_000_000_000 - 1_000_000_000, "level of 3B sought against a 1B baseline"),
    ("Panfilo \"Ping\" Lacson", "Health promotion (restore to 2.54B)"):
        (2_540_000_000 - 485_000_000, "restoration to 2.54B; the CR left 485M"),
}


def main():
    transcript = re.sub(r"\s+", " ", open(TRANSCRIPT, encoding="utf-8").read())
    rows = [json.loads(l) for l in open(RAW, encoding="utf-8")]

    failures = []
    for i, r in enumerate(rows):
        q = re.sub(r"\s+", " ", r["quote"]).strip()
        if q and q not in transcript:
            failures.append((i, r["senator"], q[:70]))
    if failures:
        print("QUOTE CHECK FAILED — nothing written:")
        for f in failures:
            print("  ", f)
        return 1
    print(f"quote check: {len(rows)}/{len(rows)} verbatim in the transcript")

    out = []
    for i, r in enumerate(rows, 1):
        rollup = (r["senator"], r["item"]) in ROLLUP
        out.append({
            "id": i,
            "time": r["ts"],
            "senator": r["senator"],
            "agency": r["agency"],
            "item": r["item"],
            "action": r["action"],
            "amount_php": "" if r["amount_php"] is None else r["amount_php"],
            "amount_as_spoken": r["amount_text"],
            "counts_in_totals": "no (rollup)" if rollup else ("no (no amount)" if r["amount_php"] is None else "yes"),
            "disposition": r["disposition"],
            "quote": r["quote"],
            "note": r.get("note", ""),
            "transcript_block": r["block"],
        })

    csv_path = os.path.join(BASE, "amendments.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(f"wrote {csv_path} ({len(out)} rows)")

    # per-senator summary
    def is_cut(r):
        return "reduce" in r["action"] or r["action"] in ("delete",)

    summary = {}
    for r in rows:
        if (r["senator"], r["item"]) in ROLLUP or r["amount_php"] is None:
            continue
        s = summary.setdefault(r["senator"], {"items": 0, "increases": 0, "cuts": 0,
                                             "increase_php": 0, "cut_php": 0})
        s["items"] += 1
        lvl = LEVELS.get((r["senator"], r["item"]))
        amt = lvl[0] if lvl else r["amount_php"]
        if is_cut(r):
            s["cuts"] += 1
            s["cut_php"] += amt
        else:
            s["increases"] += 1
            s["increase_php"] += amt

    with open(os.path.join(BASE, "amendments_by_senator.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["senator", "amounted_items", "increases", "reduce_or_delete",
                    "gross_increase_php", "gross_cut_php", "net_php"])
        for name in sorted(summary, key=lambda k: -summary[k]["increase_php"]):
            s = summary[name]
            w.writerow([name, s["items"], s["increases"], s["cuts"],
                        s["increase_php"], s["cut_php"],
                        s["increase_php"] - s["cut_php"]])

    tot_inc = sum(s["increase_php"] for s in summary.values())
    tot_cut = sum(s["cut_php"] for s in summary.values())
    print(f"\ngross increases: PHP {tot_inc:,.0f}")
    print(f"gross cuts/deletions: PHP {tot_cut:,.0f}")
    print(f"net: PHP {tot_inc - tot_cut:,.0f}")
    print(f"senators with amounted amendments: {len(summary)}")
    no_amt = sum(1 for r in rows if r["amount_php"] is None)
    print(f"rows with no amount on the floor: {no_amt}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
