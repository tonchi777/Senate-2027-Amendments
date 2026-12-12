#!/usr/bin/env python3
"""One page per senator, and a roster that links to them.

The register on the main page answers "what did the Senate do". These pages answer
"what did this senator do" — every row bearing that senator's name, with the words
he or she actually spoke and a link to the moment on the livestream, so a claim can
be cited to a section of a livestream rather than to a summary of one.

Builds:
    <out>/index.html          the roster: 22 senators, net ask, link to each page
    <out>/<slug>.html         one page per senator   (slug: surname-given)

Amounts are the register's, which are as spoken. The net ask comes from
amendments_by_senator.csv, which excludes each senator's announced package total so
that itemised lines are not counted twice.
"""
import argparse
import collections
import csv
import html
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(BASE, "tools", "site"))
from slugs import slug  # noqa: E402
import places  # noqa: E402

VIDEO = "https://www.youtube.com/watch?v=J-8Eyf5XKNQ"
POS = {"increase", "restore", "realign"}
NEG = {"reduce", "delete"}
DASH = "\u2014"


def peso(v):
    v = int(v or 0)
    a, s = abs(v), ("\u2212" if v < 0 else "")
    if a >= 1e9:
        return f"{s}\u20b1{a/1e9:,.2f}B"
    if a >= 1e6:
        return f"{s}\u20b1{a/1e6:,.1f}M"
    if a:
        return f"{s}\u20b1{a/1e3:,.0f}K"
    return "\u2014"


def yt(t):
    try:
        h, m, sec = (int(x) for x in t.split(":"))
    except ValueError:
        return VIDEO
    return f"{VIDEO}&t={h*3600+m*60+sec}s"


EXTRA_CSS = """
<style>
.t{width:100%;border-collapse:collapse;font-size:14px;margin:12px 0 6px;display:block;overflow-x:auto}
.t td.q{min-width:230px}
.pl{width:100%;border-collapse:collapse;font-size:14px;margin:10px 0 4px}
.pl th,.pl td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--rule);vertical-align:top}
.pl thead th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);font-weight:700}
.pl .n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.pl td.sub{padding-left:22px;color:var(--ink2)}
.c{text-align:center}
.t td.mut{min-width:150px}
.t td:nth-child(3){min-width:150px}
.t th,.t td{text-align:left;padding:7px 9px;border-bottom:1px solid var(--rule);vertical-align:top}
.t thead th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);font-weight:700}
.t tbody tr:hover{background:var(--soft)}
.t .n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.t .nw{white-space:nowrap;color:var(--muted);font-variant-numeric:tabular-nums}
.t .mut{color:var(--muted);font-size:13px}
.t .q{color:var(--ink2);font-style:italic}
.t .inc{color:var(--tag-sen)}
.t .cut{color:#b3261e}
.t .sp{color:var(--muted)}
.t a{text-decoration:none;font-weight:600}
.rost{width:100%;border-collapse:collapse;font-size:14.5px;margin:14px 0}
.rost th,.rost td{padding:8px 10px;border-bottom:1px solid var(--rule);text-align:left}
.rost thead th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
.rost td.n,.rost th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.rost tbody tr:hover{background:var(--soft)}
.rost a{text-decoration:none;font-weight:600}
.rost img{width:34px;height:34px;border-radius:50%;object-fit:cover;object-position:50% 18%;
 vertical-align:middle;margin-right:9px;border:1px solid var(--rule);background:var(--soft)}
.portrait{float:right;margin:0 0 14px 22px;max-width:190px}
.portrait img{width:190px;border-radius:10px;border:1px solid var(--rule);display:block;background:var(--soft)}
.portrait figcaption{font-size:11.5px;color:var(--muted);margin-top:6px;line-height:1.4}
.portrait figcaption a{font-weight:500}
@media (max-width:620px){.portrait{float:none;margin:0 0 16px}}
.pager{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:26px 0 0;
 border-top:1px solid var(--rule);padding-top:14px;font-size:14px}
.pager a{text-decoration:none;font-weight:600}
.stats{display:flex;gap:22px;flex-wrap:wrap;margin:16px 0 6px}
.stats div{min-width:120px}
.stats b{display:block;font-size:20px;color:var(--ink);font-variant-numeric:tabular-nums}
.stats span{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
</style>
"""


def load(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--register", default=os.path.join(BASE, "amendments.csv"))
    ap.add_argument("--summary", default=os.path.join(BASE, "amendments_by_senator.csv"))
    ap.add_argument("--shell", default=os.path.join(BASE, "tools", "site", "shell.html"))
    ap.add_argument("--out", default=os.path.join(BASE, "site", "senators"))
    ap.add_argument("--url", default="/budget-2027/senators/")
    ap.add_argument("--portraits", default=os.path.join(BASE, "data", "portraits.json"),
                    help="manifest written by tools/fetch_portraits.py")
    ap.add_argument("--data", default=places.DATA,
                    help="the site's budget-2027/data folder (senate_3rd_project_districts.csv, "
                         "district_infra_2027_districts.csv)")
    a = ap.parse_args()
    floor, dist = places.load_floor(a.data)
    floor_n, floor_tot = places.all_floor_total(floor)
    nofig_infra = {r["senator"] for r in load(a.register) if r["id"] in places.INFRA_NOFIG}

    def rep_name(d):
        # "Fortes, Manuel "Wowo" Jr. L." -> "Manuel "Wowo" L. Fortes Jr."; titles (M.D., Atty.) dropped
        last, _, first = dist[d][1].partition(", ")
        if not first:
            return last
        first = first.replace(", M.D.", "").replace("Atty. ", "")
        toks = first.split()
        suf = [t for t in toks if t.rstrip(".,") in ("Jr", "Sr", "II", "III", "IV")]
        rest = [t for t in toks if t not in suf]
        return " ".join(rest + [last] + suf)

    def places_box(s, rs):
        named = places.PLACES.get(s)
        if not named:
            return ""
        byid = {r["id"]: r for r in rs}
        trs = []
        for kind, value, label, ids in named:
            missing = [i for i in ids if i not in byid]
            if missing:
                sys.exit(f"{s}: place rows {missing} are not this senator's")
            read = sum(int(byid[i]["amount_php"] or 0) for i in ids)
            n, tot, by = places.place_totals(kind, value, floor, dist)
            if not n:
                sys.exit(f"{s}: no floor DPWH insertions located in {value}")
            trs.append(f'<tr><th scope="row">{html.escape(label)}</th>'
                       f'<td class="n">{peso(read) if read else "none read"}</td>'
                       f'<td class="n">{n:,}</td><td class="n"><b>{peso(tot)}</b></td></tr>')
            top = sorted(by.items(), key=lambda kv: -kv[1][1])[:3 if kind == "province" else 2]
            if kind == "region" and any(k == "province" for k, *_ in named):
                top = []      # the province named inside it lists the districts
            for d, (dn, dt) in top:
                rel = places.RELATED.get((s, d))
                rel = f", {html.escape(rel)}" if rel else ""
                trs.append(f'<tr><td class="sub">{html.escape(d.title().replace("(", "").replace(")", ""))} '
                           f'· Rep. {html.escape(rep_name(d))}{rel}</td><td></td>'
                           f'<td class="n">{dn:,}</td><td class="n">{peso(dt)}</td></tr>')
        return f"""<div class="note"><p><b>What the Senate's annexes put in the places {html.escape(s)} named.</b>
On the floor this senator asked for infrastructure in the places below. The table shows the DPWH projects the
Senate inserted at the floor stage that are located there — {peso(floor_tot)} in {floor_n:,} projects
nationwide — with the districts that received the most.</p>
<table class="pl">
<thead><tr><th>Place named</th><th class="n">Amount read</th><th class="n">Floor DPWH projects</th>
<th class="n">₱</th></tr></thead>
<tbody>{''.join(trs)}</tbody></table>
<p class="mut">This is where the projects went, not proof of who proposed them: the Senate's annexes name no
proponents, and other senators' amendments may have gone to the same places. Projects are placed in
legislative districts from the annexes' own text; see
<a href="/budget-2027/senators-dpwh-lump-sums.html">the fact sheet on the senators' DPWH lump sums</a> and
<a href="/budget-2027/who-inserted-what.html">Who Inserted What</a>.</p></div>
"""

    def home_box(s, rs):
        homes = places.HOME.get(s)
        if not homes:
            return ""
        byid = {r["id"]: r for r in rs}
        trs = []
        for value, label, ids in homes:
            missing = [i for i in ids if i not in byid]
            if missing:
                sys.exit(f"{s}: home-base rows {missing} are not this senator's")
            read = sum(int(byid[i]["amount_php"] or 0) for i in ids)
            n, tot, by = places.place_totals("province", value, floor, dist)
            if not n:
                sys.exit(f"{s}: no floor DPWH insertions located in {value}")
            trs.append(f'<tr><th scope="row">{html.escape(label)}</th>'
                       f'<td class="n">{peso(read) if read else "none read"}</td>'
                       f'<td class="n">{n:,}</td><td class="n"><b>{peso(tot)}</b></td></tr>')
            for d, (dn, dt) in sorted(by.items(), key=lambda kv: -kv[1][1]):
                rel = places.RELATED.get((s, d))
                rel = f", {html.escape(rel)}" if rel else ""
                trs.append(f'<tr><td class="sub">{html.escape(d.title().replace("(", "").replace(")", ""))} '
                           f'· Rep. {html.escape(rep_name(d))}{rel}</td><td></td>'
                           f'<td class="n">{dn:,}</td><td class="n">{peso(dt)}</td></tr>')
        shared = [o for o, h in places.HOME.items() if o != s and {v for v, *_ in h} & {v for v, *_ in homes}]
        also = (f" The same projects are shown on {' and '.join(html.escape(o) + chr(39) + 's' for o in shared)} page, "
                f"which shares this home base." if shared else "")
        extra = places.HOME_NOTE.get(s, "")
        return f"""<div class="note"><p><b>What the Senate's annexes put in {html.escape(s)}'s home base.</b>
This senator did not name these places on the floor. The table shows the DPWH projects the Senate inserted
at the floor stage that are located in the senator's home base — out of {peso(floor_tot)} in {floor_n:,}
projects nationwide — beside any DPWH or infrastructure amount the senator read on the floor, which was not
tied to a place.{also}</p>
<table class="pl">
<thead><tr><th>Home base</th><th class="n">DPWH amount read</th><th class="n">Floor DPWH projects</th>
<th class="n">₱</th></tr></thead>
<tbody>{''.join(trs)}</tbody></table>
<p class="mut">{extra}This is where the projects went, not proof of who proposed them: the Senate's annexes
name no proponents, and the projects may have come from other senators, from DPWH's own ₱44.151 billion
proposal read into the record by the Finance chair, or from the district's representative. Projects are
placed in legislative districts from the annexes' own text; see
<a href="/budget-2027/senators-dpwh-lump-sums.html">the fact sheet on the senators' DPWH lump sums</a> and
<a href="/budget-2027/who-inserted-what.html">Who Inserted What</a>.</p></div>
"""

    rows = load(a.register)
    summ = {r["senator"]: r for r in load(a.summary)}
    shell = open(a.shell, encoding="utf-8").read()
    try:
        portraits = json.load(open(a.portraits, encoding="utf-8"))
    except (OSError, ValueError):
        portraits = {}
    os.makedirs(a.out, exist_ok=True)

    by = collections.OrderedDict()
    for r in rows:
        by.setdefault(r["senator"], []).append(r)

    def net(s):
        return int(summ[s]["net_php"]) if s in summ else 0

    order = sorted(by, key=lambda s: (-net(s), s))

    for s in order:
        if slug(s) != slug(s) or not slug(s):
            sys.exit(f"bad slug for {s!r}")
    sl = {s: slug(s) for s in order}
    if len(set(sl.values())) != len(sl):
        sys.exit("duplicate slugs: " + repr(sorted(sl.values())))

    roster, pages = [], []
    for i, s in enumerate(order):
        rs = by[s]
        sm = summ.get(s, {})
        inc = int(sm.get("gross_increase_php") or 0)
        cut = int(sm.get("gross_cut_php") or 0)
        n_amt = sum(1 for r in rs if int(r["amount_php"] or 0) > 0)
        ags = collections.Counter(r["agency"] for r in rs)
        pt = portraits.get(s) or {}
        thumb = (f'<img src="img/{pt["file"]}" alt="" loading="lazy" width="34" height="34">'
                 if pt.get("file") else "")
        mark = ('<span title="Infrastructure asked for with no figure read">✓</span>'
                if s in nofig_infra else "")
        roster.append(
            f'<tr><td>{thumb}<a href="{sl[s]}.html">{html.escape(s)}</a></td>'
            f'<td class="n">{len(rs)}</td><td class="n">{n_amt}</td>'
            f'<td class="n">{len(ags)}</td>'
            f'<td class="n">{peso(inc)}</td><td class="n">{peso(cut) if cut else DASH}</td>'
            f'<td class="n"><b>{peso(inc - cut) if (inc or cut) else DASH}</b></td>'
            f'<td class="c">{mark}</td></tr>')

        trows = []
        for r in rs:
            amt = int(r["amount_php"]) if r["amount_php"] else 0
            cls = "inc" if r["action"] in POS else ("cut" if r["action"] in NEG else "sp")
            trows.append(
                f'<tr><td class="nw"><a href="{yt(r["time"])}" target="_blank" rel="noopener">'
                f'{r["time"]}</a></td>'
                f'<td>{html.escape(r["agency"])}</td>'
                f'<td>{html.escape(r["item"])}</td>'
                f'<td class="{cls}">{html.escape(r["action"])}</td>'
                f'<td class="n">{peso(amt) if amt else DASH}</td>'
                f'<td class="q">\u201c{html.escape(r["quote"])}\u201d</td>'
                f'<td class="mut">{html.escape(r["disposition"])}</td></tr>')

        prev_s = order[i - 1] if i else None
        next_s = order[i + 1] if i + 1 < len(order) else None
        pager = ['<div class="pager">']
        pager.append(f'<a href="index.html">\u2190 All 22 senators</a>'
                     if not prev_s else
                     f'<a href="{sl[prev_s]}.html">\u2190 {html.escape(prev_s)}</a>')
        if next_s:
            pager.append(f'<a href="{sl[next_s]}.html">{html.escape(next_s)} \u2192</a>')
        else:
            pager.append('<a href="index.html">All 22 senators \u2192</a>')
        pager.append('</div>')

        note = ""
        if s == "Jinggoy Estrada":
            note = ('<div class="note"><p><b>This senator cast no amendments.</b> The Secretary read '
                    'the opinion on the preventive suspension into the record, and the amendments were '
                    'not entertained.</p></div>')
        elif not n_amt:
            note = ('<div class="note"><p><b>No figure was read on the floor.</b> The amendment or '
                    'amendments were submitted in writing and read for the record; nothing in the '
                    'transcript sizes them.</p></div>')

        if n_amt and s in nofig_infra:
            note += ('<div class="note"><p><b>The totals above leave out an infrastructure ask.</b> This '
                     'senator also put in infrastructure amendments with no figure read on the floor; they '
                     'went to the Finance Committee in writing, and nothing in the transcript sizes them. '
                     'The row is in the table below with no amount.</p></div>')
        pt = portraits.get(s) or {}
        if pt.get("file"):
            lic = pt.get("license") or "see source"
            who = (pt.get("artist") or pt.get("credit") or "").strip()
            credit = f"{html.escape(who)} · {html.escape(lic)}" if who else html.escape(lic)
            src_link = pt.get("page") or pt.get("source") or ""
            via = pt.get("via") or "Wikimedia Commons"
            cap = (f'<a href="{html.escape(src_link)}" target="_blank" rel="noopener">{html.escape(via)}</a>'
                   if src_link else html.escape(via))
            portrait_html = (f'<figure class="portrait"><img src="img/{pt["file"]}" '
                             f'alt="Portrait of {html.escape(s)}" width="190">'
                             f'<figcaption>{credit} · via {cap}</figcaption></figure>')
        else:
            portrait_html = ""

        body = f"""<body>
<div class="top"><div class="in">
  <a href="/budget-2027/"><img src="/fist6.png" alt="">FY2027 Budget</a>
  <span class="who">Rep. Antonio L. Tinio \u00b7 ACT Teachers Partylist</span>
</div></div>
<main class="doc">
<p class="kicker">Senate \u00b7 7 December 2026 \u00b7 Session No. 28</p>
<h1>{html.escape(s)}</h1>
{portrait_html}
<p class="lede">The{" " if len(rs) > 1 else " "}amendment{"" if len(rs) == 1 else "s"} {html.escape(s)} put on the record during the period of amendments on
House Bill No. 10858, as spoken, each one linked to the moment on the livestream.</p>
<div class="stats">
  <div><b>{len(rs)}</b><span>amendment{"" if len(rs) == 1 else "s"}</span></div>
  <div><b>{n_amt}</b><span>with an amount</span></div>
  <div><b>{len(ags)}</b><span>agencies</span></div>
  <div><b>{peso(inc)}</b><span>proposed increases</span></div>
  <div><b>{peso(cut) if cut else DASH}</b><span>cuts</span></div>
  <div><b>{peso(inc - cut) if (inc or cut) else DASH}</b><span>net ask</span></div>
</div>
{note}
{places_box(s, rs)}
{home_box(s, rs)}
<table class="t">
<thead><tr><th>Read at</th><th>Agency</th><th>Item</th><th>Action</th><th class="n">Amount</th>
<th>What was said</th><th>Disposition</th></tr></thead>
<tbody>{''.join(trows)}</tbody></table>
<p class="mut">Amounts are as spoken, not as printed. The net ask excludes any announced package total
so that itemised lines are not counted twice. Timestamps open
<a href="{VIDEO}" target="_blank" rel="noopener">the Senate livestream</a> at the moment the senator spoke.</p>
{''.join(pager)}
</main>
<footer>
  <span>Built from the Senate livestream of 7 December 2026. Register of all 307 amendments:
  <a href="../senate-amendments-2026.html">the floor page</a>.</span>
  <span><a href="/budget-2027/">All FY2027 budget pages</a></span>
</footer>
</body>
</html>
"""
        title = f'{s} \u2014 the amendments, as spoken (Senate, 7 December 2026)'
        desc = (f'Every amendment {s} put on the record during the FY2027 budget period of '
                f'amendments, with the verbatim words and a link to the livestream.')
        head = shell.replace("{{TITLE}}", html.escape(title)).replace("{{DESC}}", html.escape(desc))
        og = [f'<meta property="og:type" content="article">',
              f'<meta property="og:title" content="{html.escape(title)}">',
              f'<meta property="og:description" content="{html.escape(desc)}">',
              f'<meta property="og:url" content="https://laging.pasulong.cc{a.url}{sl[s]}.html">',
              f'<meta name="twitter:card" content="summary">']
        if pt.get("file"):
            og.append('<meta property="og:image" content="https://laging.pasulong.cc'
                      f'{a.url}img/{pt["file"]}">')
        out = head.replace("</head>", EXTRA_CSS + "\n" + "\n".join(og) + "\n</head>") + body
        path = os.path.join(a.out, sl[s] + ".html")
        open(path, "w", encoding="utf-8").write(out)
        pages.append(path)

    # ---- roster ---------------------------------------------------------------
    n_rows = sum(len(v) for v in by.values())
    tot_inc = sum(int(rs.get("gross_increase_php") or 0) for rs in summ.values())
    tot_cut = sum(int(rs.get("gross_cut_php") or 0) for rs in summ.values())
    index_body = f"""<body>
<div class="top"><div class="in">
  <a href="/budget-2027/"><img src="/fist6.png" alt="">FY2027 Budget</a>
  <span class="who">Rep. Antonio L. Tinio \u00b7 ACT Teachers Partylist</span>
</div></div>
<main class="doc">
<p class="kicker">Senate \u00b7 7 December 2026 \u00b7 Session No. 28</p>
<h1>Every senator, and what each of them asked for</h1>
<p class="lede">Twenty-two senators, {n_rows} amendments, {peso(tot_inc)} proposed in increases and
{peso(tot_cut)} in cuts. Each name opens that senator's own page: every row, the verbatim words, and a
link to the moment on the livestream.</p>
<table class="rost">
<thead><tr><th>Senator</th><th class="n">Amendments</th><th class="n">With an amount</th>
<th class="n">Agencies</th><th class="n">Increases</th><th class="n">Cuts</th><th class="n">Net ask</th><th class="c">Infrastructure, no figure read</th></tr></thead>
<tbody>{''.join(roster)}</tbody></table>
<p class="mut">Net ask is each senator's increases less cuts, excluding announced package totals so that
itemised lines are not counted twice. The totals count only amounts spoken on the floor: a ✓ marks
the six senators who also put in infrastructure amendments with no figure read, so their totals understate
their asks. Portraits are the official photographs from
<a href="https://www.senate.gov.ph/senators/" target="_blank" rel="noopener">the Senate of the Philippines</a>. Three senators \u2014 Sotto, Lapid and Go \u2014 read no figure at
all; Estrada's amendments were not entertained. Background:
<a href="../senate-amendments-2026.html">the floor page</a>.</p>
</main>
<footer>
  <span>Built from the Senate livestream of 7 December 2026 and Committee Report No. 131.</span>
  <span><a href="/budget-2027/">All FY2027 budget pages</a></span>
</footer>
</body>
</html>
"""
    head = shell.replace("{{TITLE}}", "Every senator and what each asked for \u2014 FY2027 budget floor")
    head = head.replace("{{DESC}}", "22 senators, 307 amendments from the period of amendments on HB 10858, "
                                    "each linked to that senator's page.")
    out = head.replace("</head>", EXTRA_CSS + "</head>") + index_body
    open(os.path.join(a.out, "index.html"), "w", encoding="utf-8").write(out)
    print(f"wrote {a.out}/index.html + {len(pages)} senator pages")
    print("slugs:", ", ".join(sl[s] for s in order[:5]), "...")
    print("register rows:", n_rows)


if __name__ == "__main__":
    main()
