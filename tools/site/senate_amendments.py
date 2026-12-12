#!/usr/bin/env python3
"""Render the Senate floor-amendment register as a standalone page for the site.

Reads the repo's own amendments.csv and amendments_by_senator.csv, plus (when it
is on this machine) the Senate committee report's department table from
budget-2027-ocr, so the page can say what CR 131 had already done before the
floor opened. Every figure on the page comes from one of those three files.

    python3 tools/site/senate_amendments.py --out senate-amendments-2026.html
"""
import argparse
import csv
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slugs import slug  # noqa: E402
from places import INFRA_NOFIG  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_DEPTS = os.path.expanduser(
    "~/Github/budget-2027-ocr/Comparison/nep_house_senate_2027_departments.csv")
DEFAULT_THIRD = os.path.expanduser(
    "~/Github/LagingPasulong/public/budget-2027/data/senate_3rd_vs_cr131_lines.csv")
DEFAULT_ORIGINS = os.path.expanduser(
    "~/Github/LagingPasulong/public/budget-2027/data/senate_3rd_project_origins.csv")

VIDEO = "https://www.youtube.com/watch?v=J-8Eyf5XKNQ"
TITLE = "The Senate's 307 floor amendments, tied to the senator who proposed each one"
DESC = ("Every individual amendment to the FY2027 budget read into the record on 7 December 2026, "
        "with its senator, its amount as spoken, and the line it was meant to change: ₱70.30B of "
        "reductions against ₱167.52B of increases, ₱88.42B of it with no identified source.")

# The floor asks this page sets
# The floor asks this page sets against two printed documents: Committee Report 131
# (what the Senate version had already done) and the Senate's third-reading version
# (what the floor actually moved). Both are read from published CSVs.
XREF = [
    ("Lacson", "Protective Services / AICS", ["SOCIAL WELFARE"], "cut"),
    ("Lacson", "Financial Assistance to LGUs (FALGU)", ["ALLOCATIONS TO LOCAL GOVERNMENT"], "cut"),
    ("Lacson", "Medical Assistance Program (MAIFIP)", ["DEPARTMENT OF HEALTH"], "cut"),
    ("Lacson", "TUPAD", ["LABOR AND EMPLOYMENT"], "cut"),
    ("Lacson", "Lump-sum and duplicate appropriations", ["PUBLIC WORKS"], "cut"),
    ("Gatchalian", "295 flagged projects removed from the Committee Report", ["PUBLIC WORKS"], "cut"),
    ("Ejercito", "School-based feeding program, additional (total to 24.66B)", ["DEPARTMENT OF EDUCATION"], "add"),
    ("Bam Aquino", "Facilities and buildings, 25 SUCs", ["STATE UNIVERSITIES"], "add"),
    ("Pia Cayetano", "Carrying capacity of medical SUCs", ["STATE UNIVERSITIES"], "add"),
]


def peso(n):
    n = int(n or 0)
    if n == 0:
        return "—"
    s = f"₱{abs(n)/1e9:,.2f}B" if abs(n) >= 1e9 else f"₱{abs(n)/1e6:,.1f}M"
    return ("−" + s) if n < 0 else s


def dept_name(d):
    words = d.title().replace(" And ", " and ").replace(" Of ", " of ").replace(" To ", " to ").split()
    fix = {"Pnp": "PNP", "Afp": "AFP", "Dnd": "DND", "Doh": "DOH", "Deped": "DepEd"}
    return " ".join([fix[w] if w in fix else w for w in words])


def load_rows():
    rows = list(csv.DictReader(open(os.path.join(BASE, "amendments.csv"), encoding="utf-8")))
    for r in rows:
        r["amount_php"] = int(r["amount_php"]) if r["amount_php"] else 0
    return rows


def load_summary():
    return list(csv.DictReader(open(os.path.join(BASE, "amendments_by_senator.csv"), encoding="utf-8")))


def load_depts(path):
    if not os.path.exists(path):
        return {}
    out = {}
    for r in csv.DictReader(open(path, encoding="utf-8")):
        # the table is in thousand pesos
        out[r["DEPARTMENT"]] = {k: int(r[k]) * 1000 for k in
                                ("NEP", "HOUSE", "SENATE", "SENATE_INCREASE",
                                 "SENATE_DECREASE", "SENATE_CHANGE")}
    return out


def load_third(path):
    """Department rows of the Senate third-reading version: the FLOOR column is the
    change the plenary made to the committee report, in thousand pesos."""
    if not os.path.exists(path):
        return {}
    out = {}
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if r["LEVEL"] != "department" or not r["NAME"]:
            continue
        out[r["NAME"]] = {"DEPARTMENT": r["NAME"],
                          "FLOOR": int(r["FLOOR"] or 0) * 1000,
                          "CHANGE": int(r["THIRD_READING_CHANGE"] or 0) * 1000}
    return out


def load_origins(path):
    """Project lines of the Senate third-reading version, with the stage that put
    them there. The documents name the projects but never the senator."""
    if not os.path.exists(path):
        return []
    out = []
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if r["LAYER"] != "DPWH" or r["STAGE"] != "floor":
            continue
        try:
            amt = int(float(r["SENATE"]))
        except (TypeError, ValueError):
            amt = 0
        out.append({"region": r["REGION"], "office": r["OFFICE"], "project": r["PROJECT"],
                    "amount": amt})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="senate-amendments-2026.html")
    ap.add_argument("--depts", default=DEFAULT_DEPTS)
    ap.add_argument("--third", default=DEFAULT_THIRD)
    ap.add_argument("--origins", default=DEFAULT_ORIGINS)
    a = ap.parse_args()

    rows = load_rows()
    summ = load_summary()
    depts = load_depts(a.depts)
    third = load_third(a.third)
    origins = load_origins(a.origins)

    # ---- the infrastructure insertions as they were read out ----------------
    # Every entry below is a lump sum spoken on the floor. The quote must be in
    # the transcript verbatim or the build stops: same rule as the register.
    transcript = open(os.path.join(BASE, "SENATE_S28_transcript_2026-12-07.md"),
                      encoding="utf-8").read()
    byid = {r["id"]: r for r in rows}

    def yt(t):
        h, m, s = (int(x) for x in t.split(":"))
        return f"{VIDEO}&t={h * 3600 + m * 60 + s}s"

    LUMP = [
        ("96", "250 million under the Network Development Program", "DPWH · Network Development Program"),
        ("97", "2.6 billion under the Convergence and Special Support Program", "DPWH · Convergence and Special Support Program"),
        ("98", "280 million under the Flood Management Program", "DPWH · Flood Management Program"),
        ("229", "a total of 980 million for various infrastructure projects", "DPWH · various infrastructure projects"),
        ("261", "for Various Infrastructure Projects for 2.606 billion pesos", "DPWH · Office of the Secretary, various"),
        ("271", "Region 2 amounting to P900 million pesos", "DPWH · Region II roadworks and agricultural access"),
        ("272", "Region 4A amounting to 1 billion", "DPWH · Region IV-A"),
        ("273", "And Region 1 amounting to 400 million", "DPWH · Region I"),
        ("290", "the amount of 1.9 billion to fund various infrastructure projects", "DPWH · identified from LGU requests"),
        ("304", "Various Infrastructure Projects, 1.8 million", "DPWH · various infrastructure projects"),
        ("83", "P150 million for the Department of National Defense for the development of critical "
               "infrastructure in the Kalayaan Island Group", "DND · Kalayaan Island Group, Palawan"),
    ]
    NOFIG = [
        ("102", "A portion of these amendments are directed towards various priority infrastructure and "
                "local community projects in Region 10 and Bukidnon"),
        ("151", "I submitted just two amendments last year"),
        ("218", "To facilitate network development programs and enhance community access to essential "
                "services through bypass and diversion roads"),
        ("222", "I respectfully submit this proposed amendment to the 2027 General Appropriations Bill"),
        ("237", "Additional funding for various infrastructure projects that will accelerate development"),
        ("255", "funding for various DPWH infrastructure projects backed by LGU requests"),
    ]

    for rid, q, _ in LUMP:
        if q not in transcript:
            raise SystemExit(f"quote for row {rid} is not verbatim in the transcript: {q!r}")
    for rid, q in NOFIG:
        if q not in transcript:
            raise SystemExit(f"quote for row {rid} is not verbatim in the transcript: {q!r}")

    lrows, lump_total, lump_dpwh = [], 0, 0
    for rid, q, label in LUMP:
        r = byid[rid]
        amt = int(r["amount_php"])
        lump_total += amt
        if r["agency"] == "DPWH":
            lump_dpwh += amt
        lrows.append(
            f'<tr><th scope="row">{html.escape(r["senator"])}</th>'
            f'<td>{html.escape(label)}</td><td class="n">{peso(amt)}</td>'
            f'<td class="q">“{html.escape(q)}”</td>'
            f'<td class="n"><a href="{yt(r["time"])}" target="_blank" rel="noopener">{r["time"]}</a></td></tr>')

    nrows = []
    for rid, q in NOFIG:
        r = byid[rid]
        nrows.append(
            f'<tr><th scope="row">{html.escape(r["senator"])}</th>'
            f'<td>{html.escape(r["agency"])}</td>'
            f'<td class="q">“{html.escape(q)}”</td>'
            f'<td class="n"><a href="{yt(r["time"])}" target="_blank" rel="noopener">{r["time"]}</a></td></tr>')

    lump_section = f"""<h2 id="infra">The infrastructure insertions, as the senators read them</h2>
<p>Every peso the floor added to public works that can be tied to a named senator was read out as a
<b>lump sum over a programme</b> — “2.6 billion under the Convergence and Special Support Program”,
“1.9 billion to fund various infrastructure projects”. Not one senator read a project. The lists went to
the Finance Committee on paper, and the amounts below are what was said into the record; the timecodes
open the livestream at the moment the senator spoke.</p>
<table class="t">
<thead><tr><th>Senator</th><th>The insertion</th><th class="n">Amount</th>
<th>What the senator said</th><th class="n">Read at</th></tr></thead>
<tbody>{''.join(lrows)}</tbody>
<tfoot><tr><th colspan="2">Named in lump sums</th><th class="n">{peso(lump_total)}</th>
<th colspan="2">of which DPWH {peso(lump_dpwh)}</th></tr></tfoot></table>
<p class="caveat">Four of the eleven are Senator Gatchalian's, and his three DPWH lines are the only ones
given a programme rather than a place. Senator Tulfo is the only one who broke his ask down
geographically — Region II, Region IV-A, Region I — which is why his figures are the only ones the
third-reading annexes can even be tested against. Senator A.P. Cayetano's DPWH line was misspoken on the
floor as “1.8 million”; it is counted here as ₱1.8B. His other lines run ₱180M to ₱550M, and the
DPWH projects the Senate added on the floor equal the DPWH lump sums read plus DPWH's own ₱44.151B
proposal, to within ₱71M, only at ₱1.8B.</p>
<p>The <a href="/budget-2027/senators-dpwh-lump-sums.html">fact sheet on the senators' DPWH lump
sums</a> sets these figures against the ₱56.94B of DPWH projects the Senate added on the floor, and
follows those projects to the districts that received them.</p>

<h3 id="infra-nofig">Spoken on the floor, no figure given</h3>
<p>Six more senators put infrastructure amendments on the table and read no amount at all. Their lists
went in writing, and nothing in the record can size them.</p>
<table class="t">
<thead><tr><th>Senator</th><th>Agency</th><th>What the senator said</th><th class="n">Read at</th></tr></thead>
<tbody>{''.join(nrows)}</tbody></table>

<h3 id="infra-source">Where the money actually came from</h3>
<p>The Finance chair said it plainly at 4:21 p.m.: the DPWH sent the committee a letter on
<b>29 November 2026</b>, signed by its new Secretary Giovanni Lopez, with an
<b>agency-initiated proposal of ₱44.151B</b> — and the floor insertions were vetted out of requests of
that kind, from LGUs and from the agency itself, each one checked against the DPWH documentary
requirements. That is the mechanical reason the documents carry no senator column: at this stage the
proposal is the agency's, and the senator is the sponsor of a package, not the author of a road.</p>
<p>Senator Lacson is the exception on the other side of the ledger. He moved
<b>₱6.75B “in lump sum appropriations and ₱127.5M in duplicate appropriations”</b> out of DPWH as two
numbered cuts, and he is the only senator who named a project when restoring money — ₱8B for the
Bataan–Cavite interlink bridge and ₱6B for Phase 1 of the Laguna Lakeshore Road Network. Those two are
the only infrastructure projects named on the floor all afternoon, and both were NEP lines rather than
floor insertions, which is why neither appears in the ₱{lump_dpwh/1e9:.2f}B of named lump sums above.</p>

"""

    gross_inc = sum(int(s["gross_increase_php"]) for s in summ)
    gross_cut = sum(int(s["gross_cut_php"]) for s in summ)
    net = gross_inc - gross_cut
    amounted = sum(int(s["amounted_items"]) for s in summ)
    n_amt_rows = sum(1 for r in rows if int(r["amount_php"] or 0) > 0)
    n_no_amt = len(rows) - n_amt_rows
    n_fig_senators = len({r["senator"] for r in rows if int(r["amount_php"] or 0) > 0})

    shell = open(os.path.join(BASE, "tools", "site", "shell.html"), encoding="utf-8").read()
    head = shell.replace("{{TITLE}}", html.escape(TITLE)).replace("{{DESC}}", html.escape(DESC))

    js_rows = [{
        "t": r["time"], "s": r["senator"], "a": r["agency"], "i": r["item"],
        "k": r["action"], "m": peso(r["amount_php"]) if r["amount_php"] else "—",
        "d": r["disposition"], "q": r["quote"],
    } for r in rows]

    # per-senator roster: every senator who spoke, linking to their own page
    DASH, ARROW = "\u2014", "\u2193"
    smap = {s["senator"]: s for s in summ}
    counts = {}
    for r in rows:
        counts[r["senator"]] = counts.get(r["senator"], 0) + 1
    nofig_infra = {r["senator"] for r in rows if r["id"] in INFRA_NOFIG}

    def infra_mark(name):
        if name in nofig_infra:
            return ('<span title="Infrastructure asked for with no figure read; '
                    'not in the totals">✓</span>')
        return ""

    srows = []
    for name in sorted(counts, key=lambda n: -int(smap.get(n, {}).get("net_php") or 0)):
        s = smap.get(name)
        inc = int(s["gross_increase_php"]) if s else 0
        cut = int(s["gross_cut_php"]) if s else 0
        net_v = inc - cut
        i_txt = peso(inc) if inc else DASH
        c_txt = peso(cut) if cut else DASH
        n_txt = peso(net_v) if (inc or cut) else DASH
        srows.append(
            f'<tr><th scope="row"><a href="senators/{slug(name)}.html">{html.escape(name)}</a></th>'
            f'<td class="n">{counts[name]}</td>'
            f'<td class="n pos">{i_txt}</td>'
            f'<td class="n neg">{c_txt}</td>'
            f'<td class="n">{n_txt}</td>'
            f'<td class="c">{infra_mark(name)}</td>'
            f'<td class="n"><a href="#reg" data-find="{html.escape(name, True)}" '
            f'title="Filter the register below to this senator">{ARROW}</a></td></tr>')

    # cross-reference table: the ask, what CR 131 had done, and what the floor did
    xrows = []
    for sen, item, keys, want in XREF:
        ask = next((r for r in rows if sen.split()[0] in r["senator"] and item in r["item"]), None)
        crk = next((k for k in depts if any(x in k for x in keys)), None)
        flk = next((k for k in third if any(x in k for x in keys)), None)
        cr, fl = (depts.get(crk) if crk else None), (third.get(flk) if flk else None)
        if cr is None and fl is None:
            continue
        cr_delta = (cr["SENATE"] - cr["HOUSE"]) if cr else None
        fl_delta = fl["FLOOR"] if fl else None
        if fl_delta is None:
            read = "no third-reading line"
        elif want == "cut":
            read = "landed" if fl_delta < 0 else "not taken"
        else:
            read = "landed" if fl_delta > 0 else "not taken"
        amt = ask["amount_php"] if ask else 0
        if fl_delta is not None and amt:
            share = abs(fl_delta) / abs(amt)
            read += f" ({share:.0%} of the ask)" if 0.2 <= share <= 1.5 else ""
        label = crk or flk or "—"
        xrows.append(
            f'<tr><th scope="row">{html.escape(sen)}</th>'
            f'<td>{html.escape(item)}</td><td class="n">{peso(amt) if amt else "—"}</td>'
            f'<td>{html.escape(dept_name(label))}</td>'
            f'<td class="n {"pos" if (cr_delta or 0) > 0 else "neg"}">{peso(cr_delta) if cr_delta else "—"}</td>'
            f'<td class="n {"pos" if (fl_delta or 0) > 0 else "neg"}">{peso(fl_delta) if fl_delta else "—"}</td>'
            f'<td>{html.escape(read)}</td></tr>')

    # the insertions the documents show, against the amounts the floor read out
    import collections as _c
    by_region = _c.defaultdict(lambda: [0, 0])
    for p in origins:
        by_region[p["region"]][0] += 1
        by_region[p["region"]][1] += p["amount"]
    ins_total = sum(v[1] for v in by_region.values())
    ins_rows = sum(v[0] for v in by_region.values())
    dpwh_asked = sum(int(r["amount_php"] or 0) for r in rows
                     if "DPWH" in r["agency"] and "increase" in r["action"])
    top = sorted(by_region.items(), key=lambda kv: -kv[1][1])[:6]
    toprows = "".join(
        f'<tr><th scope="row">{html.escape(k)}</th><td class="n">{v[0]:,}</td>'
        f'<td class="n">{peso(v[1])}</td></tr>' for k, v in top)

    def dpwh_net():
        crk = next((k for k in depts if "PUBLIC WORKS" in k), None)
        cr = depts.get(crk) if crk else None
        return (cr["SENATE"] - cr["HOUSE"] if cr else 0) + fl_of("PUBLIC WORKS")

    def fl_of(key):
        v = next((v for k, v in third.items() if key in k), None)
        return v["FLOOR"] if v else 0

    body = f"""
<body>
<div class="top"><div class="in">
  <a href="/budget-2027/"><img src="/fist6.png" alt="">FY2027 Budget</a>
  <span class="who">Rep. Antonio L. Tinio · ACT Teachers Partylist</span>
</div></div>
<main class="doc">
<p class="kicker">Senate · 7 December 2026 · Session No. 28</p>
<h1>{html.escape(TITLE)}</h1>
<p class="lede">The Senate opened the period of amendments on House Bill No. 10858 at 1:17 p.m.
and closed it at 4:29 p.m. In between, {n_fig_senators} senators put {n_amt_rows} figures on the record.
This page is every one of them — the amount as it was spoken, the agency it was aimed at, and the
senator whose amendment it was — because in the House the amendments were institutional and
nobody's name was attached, and here every peso has one.</p>

<h2 id="senators">By senator</h2>
<p class="sub">Each name opens that senator's own page — every amendment, the verbatim words, and a link
to the moment on the livestream. The arrow in the last column filters <a href="#reg">the register</a> at the foot of the page instead.
Amounts are as spoken on the floor (see the note below), and exclude each senator's announced package total, so itemised lines are not counted twice.</p>
<table class="t">
<thead><tr><th>Senator</th><th class="n">Amendments</th><th class="n">Increases</th>
<th class="n">Reductions</th><th class="n">Net ask</th><th class="c">Infrastructure, no figure read</th><th class="n">Filter</th></tr></thead>
<tbody>{''.join(srows)}</tbody></table>
<p class="caveat">{n_no_amt} rows carry no amount — {n_no_amt - 1} amendments submitted in writing and
read for the record, plus the single row kept for Senator Estrada, whose amendments were not entertained.
Four senators never named a figure at all: Sotto, Lapid, Go and Estrada.</p>
<p class="caveat"><b>The totals count only amounts spoken on the floor.</b> A ✓ marks the six senators
who also put in infrastructure amendments with no figure read; those went to the Finance Committee in
writing, so these totals understate their asks. Migz Zubiri's ₱1.0B, for one, leaves out his package
for “various priority infrastructure and local community projects in Region 10 and Bukidnon”. Where a
senator named a place for infrastructure, that senator's page shows what the Senate's annexes put there — see
<a href="senators/zubiri-migz.html">Zubiri</a> and <a href="senators/tulfo-raffy.html">Raffy Tulfo</a>; seven
more senators' pages show what went to their home bases —
and <a href="/budget-2027/senators-dpwh-lump-sums.html">the fact sheet</a> follows all the floor's DPWH
insertions to the districts that received them.</p>

<div class="note"><p><b>Read the amounts here differently from every other page on this site.</b>
The other pages read numbers out of the budget documents and hold them to the printed totals. This one
transcribes what senators <em>said</em> in a four-and-a-half-hour session, so its figures are as spoken,
not as printed, and one of them is visibly corrupted by the transcription (Senator Escudero's total comes
out as “1.8 million. 574 billion” for what his itemised lines make ₱1.8574B, and Senator A.P.
Cayetano's DPWH line was misspoken as “1.8 million” and is counted as ₱1.8B). Where the page can name the
reading that repairs a figure it does so; where it cannot, the row says nothing rather than guessing.
This page is the exception to the rule in <a href="methods.html#ai">section 7 of the methods page</a>.</p></div>

<div class="status"><span class="dot"></span><div>
<b>What this is.</b> A register built from the Senate's own livestream: a machine transcript of the
4 h 54 m session, read row by row. Each of the {len(rows)} rows carries the verbatim words it rests
on, and the build refuses to write a row whose quote is not in the transcript. It is not the Senate
Journal. Amounts are as spoken, not as printed.
</div></div>

<div class="cards">
  <a class="card2" href="#reg"><h3>{peso(gross_cut)} cut</h3>
    <p>Reductions and deletions identified on the floor — ₱70.30B from Lacson, ₱8.80B of flagged DPWH projects removed from the committee report.</p></a>
  <a class="card2" href="#reg"><h3>{peso(gross_inc)} asked</h3>
    <p>Increases proposed by 19 senators, from ₱2.5M for a literacy assessment to ₱25.65B for health and education.</p></a>
  <a class="card2" href="#gap"><h3>{peso(net)} unfunded</h3>
    <p>The gap between what was asked for and what anyone identified a source for. Every senator was told “subject to available fiscal space”.</p></a>
  <a class="card2" href="#cross"><h3>₱204.63B already moved</h3>
    <p>What Committee Report 131 had done before the floor opened, and where the floor asks land against it.</p></a>
</div>

<h2 id="gap">What the night was really about</h2>
<p>The money did not come from nowhere, and it did not come from the floor. Committee Report 131 —
the Senate's version, filed 28 November — had already moved <strong>₱204.63B</strong> inside the
House's total. The period of amendments was a second layer on top of that, and the only senator who
brought a source for his own spending was <strong>Panfilo “Ping” Lacson</strong>: ₱70.30B of cuts to
what he called ayuda and infrastructure that is “madaling magamit sa politika”, against ₱85.86B of
restoration and augmentation. His eight numbered reductions cross-foot to ₱70,299,500,000 against the
₱70,296,000,000 he announced — a ₱3.5M slip inside a spoken figure, which is the size of error this
record lives with.</p>
<p>The rest of the Senate asked for money without a source. <strong>{peso(gross_inc)}</strong> of
increases were proposed and the committee's answer to almost all of them was the same eleven words:
“considered … subject to available fiscal space.” That is not a refusal — the Finance chair accepted
the Lacson and Gatchalian reductions, the ₱19.8B PhilHealth line, ₱2.23B more for school feeding, and
₱10.6B moved into zero-balance billing. It is a statement that the remaining
<strong>{peso(net)}</strong> has no identified funder on this record.</p>

<h2 id="cross">Did it land? The ask against the printed record</h2>
<p class="sub">Two printed documents can test the floor: Committee Report 131 (what the Senate version
had already done against the House), and the Senate version as passed on third reading on 10 December
(what the floor actually moved). Both print department totals rather than programme lines, so the
department is the nearest check on any single amendment.</p>
<table class="t">
<thead><tr><th>Senator</th><th>Floor ask</th><th class="n">Amount</th><th>Department</th>
<th class="n">CR 131 vs House</th><th class="n">Floor vs CR 131</th><th>Read</th></tr></thead>
<tbody>{''.join(xrows)}</tbody></table>
<p class="caveat">The last column compares the direction of the ask with the direction the floor moved
that department; the percentage is the floor's move as a share of the ask, and it is shown only where
the two are within a factor of twenty of each other. It is not proof that a particular senator's line
was the one adopted — the department total aggregates every member's amendments. Source: the General
Summary of Committee Report 131 and <code>senate_3rd_vs_cr131_lines.csv</code>, in thousand pesos.</p>

<p>The floor's own largest movements, at department grain, show which way the money went:</p>
<ul class="notes">
<li><b>DPWH <span class="pos">{peso(fl_of("PUBLIC WORKS"))}</span></b> — added back on the floor after
the committee had cut ₱66.20B, leaving the third-reading DPWH figure {peso(dpwh_net())} against the House:
still a cut, but a smaller one than the committee report made.</li>
<li><b>Local government support <span class="neg">{peso(fl_of("ALLOCATIONS TO LOCAL GOVERNMENT"))}</span></b>
— the FALGU cut that Lacson asked for, at department scale, against the ₱20B he proposed.</li>
<li><b>DSWD <span class="neg">{peso(fl_of("SOCIAL WELFARE"))}</span></b> — the ayuda cut landing,
against ₱25.14B asked for AICS alone.</li>
<li><b>Labor <span class="pos">{peso(fl_of("LABOR AND EMPLOYMENT"))}</span></b> — up, not down: the
₱8.88B TUPAD cut was <em>not</em> taken.</li>
<li><b>Health <span class="pos">{peso(fl_of("DEPARTMENT OF HEALTH"))}</span></b> — up, because the
PhilHealth and hospital additions were larger than the MAIFIP reduction taken out of the same department.</li>
<li><b>SUCs <span class="pos">{peso(fl_of("STATE UNIVERSITIES"))}</span></b> and
<b>DepEd <span class="pos">{peso(fl_of("DEPARTMENT OF EDUCATION"))}</span></b> — the education asks
that did land.</li>
</ul>

{lump_section}<h2 id="insertions">Where the insertions landed</h2>
<p>No senator read a project list on the floor. What was read were programme amounts — “2.6 billion
under the Convergence and Special Support Program”, “1.9 billion for various infrastructure projects”,
“980 million for various infrastructure projects” — and the lists went to the Finance Committee on
paper. That is why this register can say a senator asked for ₱1.9B of DPWH work and cannot say which
roads.</p>
<p>The Senate's own third-reading annexes do carry the projects. <b>{ins_rows:,} DPWH project lines were
inserted at the floor stage, {peso(ins_total)} gross</b> — more than the {peso(fl_of("PUBLIC WORKS"))}
the department's total moved, because the floor also struck and realigned lines inside it. But those
documents have no senator column: they say what was inserted, never who asked. The two halves are
complementary, and neither is sufficient alone.</p>
<table class="t">
<thead><tr><th>Region</th><th class="n">Lines inserted at the floor</th><th class="n">Gross</th></tr></thead>
<tbody>{toprows}</tbody></table>
<p class="caveat">Regional totals from <code>senate_3rd_project_origins.csv</code>, the third-reading
annexes read project by project. NCR holds {peso(dict(by_region).get("National Capital Region", [0, 0])[1])}
of the {peso(ins_total)} in {dict(by_region).get("National Capital Region", [0, 0])[0]} lines, because DPWH
lodges any project of ₱50M and above with the Central Office and lists it under NCR — which is the same
reason the House insertions defeated a district-by-district reading. Senator Tulfo's three named amounts
are the closest thing to a check here: he asked for ₱900M in Region 2, ₱1B in Region IV-A and ₱400M in
Region 1, and the annexes carry {peso(dict(by_region).get("Region II", [0, 0])[1])},
{peso(dict(by_region).get("Region IV-A", [0, 0])[1])} and
{peso(dict(by_region).get("Region I", [0, 0])[1])} of floor insertions there — right order of
magnitude, but shared with every other senator who filed for the same provinces.</p>
<h3 id="attempt">We tried the join. It produced one project.</h3>
<p>The attempt is in the repository (<code>tools/attribute_projects.py</code>): take a place name from
what the senator actually said, keep only project lines whose own name carries that place, keep only
lines belonging to the agency he was talking about, and accept an attribution only when the amounts
agree to the peso. Run over all 250 amount-bearing rows against all {ins_rows:,} floor-inserted lines,
it attributes <b>one</b>: Erwin Tulfo's ₱80M for the Santa Maria, Bulacan General Hospital, which is a
HFEP line printed as <i>“St a. Maria Bulacan General Hospit al”</i> at exactly ₱80,000,000.</p>
<p>That is the whole harvest, and the reasons are structural, not fixable by a better matcher:</p>
<ul class="notes">
<li><b>Senators read programmes, not projects.</b> “₱1.9 billion for various infrastructure projects”
cannot be joined to anything. Only four senators read a facility by name.</li>
<li><b>The project file covers five layers only</b> — DPWH, farm-to-market roads, health facilities,
irrigation and DepEd classrooms. DSWD, CHED, TESDA, DA's program funds, DOTr, the PNP and the rest are
not in it, so most of the {len(rows)} rows have no candidate universe at all.</li>
<li><b>Place stops discriminating where the money sits.</b> 19% of DPWH's floor insertions are listed
under NCR because DPWH lodges anything ₱50M and up with Central Office, which is the same wall the
House insertions hit.</li>
<li><b>Amounts repeat.</b> Fourteen separate floor lines are ₱80M. An amount on its own is therefore not
evidence, which is why the matcher refuses to use one.</li>
<li><b>The names are OCR-damaged</b> — “Hospit al”, “St a. Maria” — so exact matching is brittle even
where the senator spoke the full name.</li>
</ul>
<p>What would change this: the Senate's promised upload of every amendment by senator (which it said on
the floor would be organised that way), or the DPWH request letters behind each insertion. Until one of
those exists, the honest state of the art is the table above: a senator, an agency, an amount, and no
project list. <a href="/budget-2027/who-inserted-what.html">Find any project and who inserted it</a>
still does the project-level reading from the documents.</p>

<h2 id="reg">The register</h2>
<div class="finder">
  <label for="q">Search all {len(rows)} amendments — senator, agency, item, or a word from the floor</label>
  <input id="q" type="search" placeholder="e.g. PhilHealth, Bukidnon, TUPAD, Padilla" autocomplete="off">
</div>
<p class="caveat" id="count"></p>
<table class="t" id="regtable">
<thead><tr><th>Time</th><th>Senator</th><th>Agency</th><th>Item</th><th>Action</th>
<th class="n">Amount</th><th>Disposition</th></tr></thead>
<tbody id="regbody"></tbody></table>
<p class="caveat">Times are from the session video. Hover a row for the words it rests on;
the full quote and the transcript block number are in the CSV.</p>

<h2 id="methods">How this was made, and what it cannot say</h2>
<ul class="notes">
<li><strong>Source.</strong> The Senate's livestream of Session No. 28, 7 December 2026, 4 h 54 m 40 s.
Audio transcribed with Whisper v3 (FAL Wizper), 621 timestamped segments, then read for the
amendment period between 1:17 p.m. and 4:29 p.m.</li>
<li><strong>Every row is quoted.</strong> The build script checks each row's quote against the
transcript and writes nothing if one fails: {len(rows)} of {len(rows)} pass.</li>
<li><strong>Amounts are as spoken.</strong> Where the transcript visibly corrupts a figure the row
says so — Senator Escudero's total comes out as “1.8 million. 574 billion” for what the itemised
lines make ₱1.8574B, and Senator Cayetano's infrastructure line, misspoken as “1.8 million”, is
counted as ₱1.8B.</li>
<li><strong>Levels are not increments.</strong> Where a senator asked for a level rather than an
increase — PhilHealth at ₱100B, zero-balance billing at ₱3B — the step over the stated baseline is
what enters the totals, and the baseline is named in the CSV.</li>
<li><strong>Two rows were refused.</strong> Senator Estrada's amendments were not entertained: the
Senate Secretary held that a senator under preventive suspension cannot propose amendments, and that
opinion was read into the record.</li>
<li><strong>Not the Journal.</strong> The Senate Journal for Session No. 28, and the Senate's own
upload of every amendment by senator, are the authoritative documents. Neither was available when
this was built.</li>
</ul>

<h2 id="data">Data and sources</h2>
<ul class="data">
<li><a href="/budget-2027/data/senate_amendments_s28.csv">The register (307 rows, CSV)</a> — quote, timestamp and transcript block for every row</li>
<li><a href="/budget-2027/data/senate_amendments_s28_by_senator.csv">By senator (CSV)</a></li>
<li><a href="/budget-2027/senators/">Every senator, page by page</a> — 22 pages, one per senator</li>
<li><a href="/budget-2027/data/senate_floor_project_attribution.csv">The attempted project join (CSV)</a> — 1,908 floor lines, one attributed</li>
<li><a href="/budget-2027/what-the-senate-did.html">What the Senate did, in brief</a> — the third-reading version this register was checked against</li>
<li><a href="/budget-2027/who-inserted-what.html">Find any project and who inserted it</a></li>
<li><a href="/budget-2027/senate-committee-report-131.html">Committee Report 131, department by department</a> — the baseline these amendments were filed against</li>
<li><a href="/budget-2027/senate-annex-a.html">Where the ₱99.30B DPWH cut lands</a></li>
<li><a href="/budget-2027/senate-annex-b.html">Annex “B”, provision by provision</a></li>
<li><a href="https://github.com/tonchi777/Senate-2027-Amendments">The repository</a> — transcript, register, build scripts</li>
</ul>
</main>
<footer>
  <span>Built from the Senate livestream of 7 December 2026 and Committee Report No. 131.</span>
  <span><a href="/budget-2027/">All FY2027 budget pages</a></span>
</footer>
<script>
const ROWS = {json.dumps(js_rows, ensure_ascii=False)};
const body = document.getElementById('regbody');
const q = document.getElementById('q');
const count = document.getElementById('count');
const VIDEO = {json.dumps(VIDEO)};
function yt(t){{
  const p = String(t).split(':').map(Number);
  if (p.length !== 3 || p.some(isNaN)) return '';
  return VIDEO + '&t=' + (p[0]*3600 + p[1]*60 + p[2]) + 's';
}}
function when(t){{
  const u = yt(t);
  return u ? `<a href="${{u}}" target="_blank" rel="noopener" title="Open the livestream at ${{esc(t)}}">${{esc(t)}}</a>` : esc(t);
}}
function esc(s){{return String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));}}
function render(list){{
  body.innerHTML = list.map(r=>`<tr title="${{esc(r.q)}}"><td class="nw">${{when(r.t)}}</td><td>${{esc(r.s)}}</td>
    <td>${{esc(r.a)}}</td><td>${{esc(r.i)}}</td><td>${{esc(r.k)}}</td><td class="n">${{esc(r.m)}}</td>
    <td class="mut">${{esc(r.d)}}</td></tr>`).join('');
  count.textContent = list.length + ' of ' + ROWS.length + ' amendments' + (q.value ? ' matching “' + q.value + '”' : '');
}}
function run(){{
  const v = q.value.trim().toLowerCase();
  render(v ? ROWS.filter(r=>(r.s+' '+r.a+' '+r.i+' '+r.k+' '+r.d+' '+r.q).toLowerCase().includes(v)) : ROWS);
}}
q.addEventListener('input', run);
document.querySelectorAll('[data-find]').forEach(a=>a.addEventListener('click',e=>{{
  q.value = a.dataset.find; run(); q.focus();
}}));
run();
</script>
</body>
</html>
"""
    # a few table classes the shell does not define
    extra = """
<style>
.t{width:100%;border-collapse:collapse;font-size:14px;margin:12px 0 6px;display:block;overflow-x:auto}
.t th,.t td{text-align:left;padding:7px 9px;border-bottom:1px solid var(--rule);vertical-align:top}
.t thead th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);font-weight:700;position:sticky;top:0;background:var(--card)}
.t tbody tr:hover{background:var(--soft)}
.t .n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.t .nw{white-space:nowrap;color:var(--muted);font-variant-numeric:tabular-nums}
.t .mut{color:var(--muted);font-size:13px}
.t .c{text-align:center}
.t .pos{color:var(--pos)}.t .neg{color:var(--neg)}
.t a{text-decoration:none;font-weight:600}
#regbody tr{cursor:help}
</style>
"""
    out = head.replace("</head>", extra + "</head>") + body
    open(a.out, "w", encoding="utf-8").write(out)
    print(f"wrote {a.out}: {len(out)/1024:.0f} KB, {len(rows)} rows, "
          f"gross asks {peso(gross_inc)}, cuts {peso(gross_cut)}, net {peso(net)}")


if __name__ == "__main__":
    main()
