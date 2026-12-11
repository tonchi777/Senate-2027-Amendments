"""Infrastructure asked for with no figure, and the places senators named for it.

Shared by senate_amendments.py (the by-senator table) and senators.py (the roster
and the senator pages).

The register counts only amounts spoken on the floor. Six senators put
infrastructure amendments in with no figure read, so their totals understate
their asks; the tables mark them. Two senators named places for infrastructure:
Zubiri (Region 10 and Bukidnon, row 102) and Raffy Tulfo (Regions I, II and IV-A,
rows 271-273). For those places the senator pages show what the third-reading
annexes put there: the Senate's DPWH projects inserted at the floor stage and
located in the place's legislative districts. That is where the projects went,
not who proposed them; the annexes name no proponents.

The figures come from budget-2027-ocr's `senate_3rd_project_districts.csv`
(LAYER=DPWH, ORIGIN=Senate insertion, STAGE=floor), with each district's region
from `district_infra_2027_districts.csv`; both are on the site under data/.
"""
import csv
import os

DATA = os.path.expanduser("~/Github/LagingPasulong/public/budget-2027/data")

# register rows: infrastructure amendments read with no figure
INFRA_NOFIG = {"102", "151", "218", "222", "237", "255"}

# senator -> the places named for infrastructure, each with the register row(s) that name it
# (kind, value, label, rows)
PLACES = {
    "Migz Zubiri": [
        ("region", "Region X", "Region 10 (Northern Mindanao)", ["102"]),
        ("province", "BUKIDNON", "Bukidnon", ["102"]),
    ],
    "Raffy Tulfo": [
        ("region", "Region IV-A", "Region IV-A (CALABARZON)", ["272"]),
        ("region", "Region II", "Region 2 (Cagayan Valley)", ["271"]),
        ("region", "Region I", "Region 1 (Ilocos)", ["273"]),
    ],
}

# relationships stated beside a district, confirmed by the office
RELATED = {
    "BUKIDNON (THIRD DISTRICT)": "the senator's wife",
}


def province(district):
    return district.split(" (")[0]


def load_floor(data=DATA):
    """The Senate's floor-inserted DPWH projects with a district, and district -> (region, representative)."""
    dist = {}
    with open(os.path.join(data, "district_infra_2027_districts.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            dist[r["DISTRICT"]] = (r["REGION"], r["REPRESENTATIVE"])
    floor = []
    with open(os.path.join(data, "senate_3rd_project_districts.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (r["LAYER"], r["ORIGIN"], r["STAGE"]) == ("DPWH", "Senate insertion", "floor"):
                floor.append(r)
    if not floor:
        raise SystemExit("no floor-inserted DPWH projects in senate_3rd_project_districts.csv")
    return floor, dist


def place_totals(kind, value, floor, dist):
    """(projects, pesos, {district: [projects, pesos]}) for the floor DPWH insertions located in a place."""
    n, tot, by = 0, 0, {}
    for r in floor:
        d = r["DISTRICT"]
        if not d or d not in dist:
            continue
        if (kind == "region" and dist[d][0] == value) or (kind == "province" and province(d) == value):
            amt = int(r["CHANGE"])
            n += 1
            tot += amt
            by.setdefault(d, [0, 0])
            by[d][0] += 1
            by[d][1] += amt
    return n, tot, by


def all_floor_total(floor):
    return len(floor), sum(int(r["CHANGE"]) for r in floor)
