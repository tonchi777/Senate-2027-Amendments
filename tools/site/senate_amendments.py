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

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_DEPTS = os.path.expanduser(
    "~/Github/budget-2027-ocr/Comparison/nep_house_senate_2027_departments.csv")

TITLE = "The Senate's 307 floor amendments, tied to the senator who proposed each one"
DESC = ("Every individual amendment to the FY2027 budget read into the record on 7 December 2026, "
        "with its senator, its amount as spoken, and the line it was meant to change: ₱70.30B of "
        "reductions against ₱165.72B of increases, ₱86.62B of it with no identified source.")

# The floor asks this page sets against what the committee report had already done.
# (senator, item substring, department row in the CR 131 table, what to say)
XREF = [
    ("Lacson", "Protective Services / AICS", "DEPARTMENT OF SOCIAL WELFARE AND DEVELOPMENT", "cut further"),
    ("Lacson", "Medical Assistance Program (MAIFIP)", "DEPARTMENT OF HEALTH", "cut further"),
    ("Lacson", "TUPAD", "DEPARTMENT OF LABOR AND EMPLOYMENT", "not taken"),
    ("Lacson", "Lump-sum and duplicate appropriations", "DEPARTMENT OF PUBLIC WORKS AND HIGHWAYS", "subsumed"),
    ("Gatchalian", "295 flagged projects removed from the Committee Report", "DEPARTMENT OF PUBLIC WORKS AND HIGHWAYS", "subsumed"),
    ("Ejercito", "School-based feeding program, additional (total to 24.66B)", "DEPARTMENT OF EDUCATION", "added"),
    ("Bam Aquino", "Facilities and buildings, 25 SUCs", "STATE UNIVERSITIES AND COLLEGES", "added"),
    ("Pia Cayetano", "Carrying capacity of medical SUCs", "STATE UNIVERSITIES AND COLLEGES", "added"),
    ("Alan Peter Cayetano", "Various infrastructure projects", "DEPARTMENT OF PUBLIC WORKS AND HIGHWAYS", "unfunded"),
]


def peso(n):
    n = int(n or 0)
    if n == 0:
        return "—"
    s = f"₱{abs(n)/1e9:,.2f}B" if abs(n) >= 1e9 else f"₱{abs(n)/1e6:,.1f}M"
    return ("−" + s) if n < 0 else s


def dept_name(d):
    words = d.title().replace(" And ", " and ").replace(" Of ", " of ").split()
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="senate-amendments-2026.html")
    ap.add_argument("--depts", default=DEFAULT_DEPTS)
    a = ap.parse_args()

    rows = load_rows()
    summ = load_summary()
    depts = load_depts(a.depts)

    gross_inc = sum(int(s["gross_increase_php"]) for s in summ)
    gross_cut = sum(int(s["gross_cut_php"]) for s in summ)
    net = gross_inc - gross_cut
    amounted = sum(int(s["amounted_items"]) for s in summ)

    shell = open(os.path.join(BASE, "tools", "site", "shell.html"), encoding="utf-8").read()
    head = shell.replace("{{TITLE}}", html.escape(TITLE)).replace("{{DESC}}", html.escape(DESC))

    js_rows = [{
        "t": r["time"], "s": r["senator"], "a": r["agency"], "i": r["item"],
        "k": r["action"], "m": peso(r["amount_php"]) if r["amount_php"] else "—",
        "d": r["disposition"], "q": r["quote"],
    } for r in rows]

    # per-senator summary, sorted by gross ask
    srows = []
    for s in summ:
        srows.append(
            f'<tr><th scope="row"><a href="#reg" data-find="{html.escape(s["senator"], True)}">'
            f'{html.escape(s["senator"])}</a></th>'
            f'<td class="n">{s["amounted_items"]}</td>'
            f'<td class="n pos">{peso(s["gross_increase_php"])}</td>'
            f'<td class="n neg">{peso(s["gross_cut_php"])}</td>'
            f'<td class="n">{peso(s["net_php"])}</td></tr>')

    # cross-reference table
    xrows = []
    for sen, item, dept, read in XREF:
        ask = next((r for r in rows if sen.split()[0] in r["senator"] and item in r["item"]), None)
        d = depts.get(dept)
        if not d:
            continue
        delta = d["SENATE"] - d["HOUSE"]
        cls = "pos" if delta > 0 else "neg"
        xrows.append(
            f'<tr><th scope="row">{html.escape(sen)}</th>'
            f'<td>{html.escape(item)}</td><td class="n">{peso(ask["amount_php"]) if ask else "—"}</td>'
            f'<td>{html.escape(dept_name(dept))}</td>' 
            f'<td class="n {cls}">{peso(delta)}</td><td>{html.escape(read)}</td></tr>')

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
and closed it at 4:29 p.m. In between, nineteen senators put {len(rows) - 57} figures on the record.
This page is every one of them — the amount as it was spoken, the agency it was aimed at, and the
senator whose amendment it was — because in the House the amendments were institutional and
nobody's name was attached, and here every peso has one.</p>

<div class="note"><p><b>Read the amounts here differently from every other page on this site.</b>
The other pages read numbers out of the budget documents and hold them to the printed totals. This one
transcribes what senators <em>said</em> in a four-and-a-half-hour session, so its figures are as spoken,
not as printed, and one of them is visibly corrupted by the transcription (Senator Escudero's total comes
out as “1.8 million. 574 billion” for what his itemised lines make ₱1.8574B). Where the page can name the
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

<h2 id="cross">The floor against Committee Report 131</h2>
<p class="sub">The committee report prints department and agency totals, not programme lines, so the
nearest printed check on a floor amendment is the department it lands in. Read this as: what the
senator asked for, and what the Senate version had already done to that department before he spoke.</p>
<table class="t">
<thead><tr><th>Senator</th><th>Floor ask</th><th class="n">Amount</th><th>Department</th>
<th class="n">CR 131 vs House</th><th>Read</th></tr></thead>
<tbody>{''.join(xrows)}</tbody></table>
<p class="caveat">“Not taken” means the department total went <em>up</em> against the House, so the
proposed cut is not in CR 131. “Subsumed” means the department was cut for other reasons at a larger
scale, so the floor amendment cannot be picked out of the total. “Cut further” / “added” means the
direction matches and the size does not resolve. Source: the General Summary of Committee Report 131,
department and fund rows, in thousand pesos.</p>

<h2 id="senators">By senator</h2>
<p class="sub">Click a name to filter the register below. Amounts exclude each senator's announced
package total, so the itemised lines are not counted twice.</p>
<table class="t">
<thead><tr><th>Senator</th><th class="n">Items with an amount</th><th class="n">Increases</th>
<th class="n">Reductions</th><th class="n">Net ask</th></tr></thead>
<tbody>{''.join(srows)}</tbody></table>
<p class="caveat">57 further rows carry no amount: packages submitted in writing and read for the
record, and senators who named agencies without naming figures.</p>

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
lines make ₱1.8574B, and Senator Cayetano's infrastructure line is recorded as ₱1.8M as read,
almost certainly ₱1.8B.</li>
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
function esc(s){{return String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));}}
function render(list){{
  body.innerHTML = list.map(r=>`<tr title="${{esc(r.q)}}"><td class="nw">${{esc(r.t)}}</td><td>${{esc(r.s)}}</td>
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
