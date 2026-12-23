# Senate 2027 Amendments

Who proposed what in the Senate's period of amendments on the **FY2027 national
budget** — every individual amendment read into the record on **7 December 2026**
(Session No. 28), tied to the senator who proposed it, with the timestamp and the
verbatim words behind each row.

This is the Senate counterpart to `BARSc-2027`. In the House the amendments were
institutional and nobody's name was attached; in the Senate each one belongs to a
senator, which is the whole reason this record exists.

- **Session:** Senate No. 28, 7 December 2026, called to order 12:38, adjourned
  4:54 p.m.
- **Business:** HB 10858 (FY2027 GAB) on second reading; period of individual
  amendments opened 13:17, closed 16:29; bill approved on second reading the same
  day, and on third reading on 10 December, **16–1–1** (A.P. Cayetano against,
  Imee Marcos abstained).
- **Source video:** https://www.youtube.com/watch?v=J-8Eyf5XKNQ (4:54:40)
- **Committee report amended:** CR 131 (Committee on Finance, 28 November 2026)

> ⚠️ **Media note:** the 286 MB source audio and the 25-minute segments are kept
> locally in `~/Documents/TonchiVault/Hearings/Senate_S28/` and are **not
> committed**. The video itself is not downloaded — only its audio track.

## Contents

| File | What it is |
|---|---|
| `S28-Senate-Amendments-Notes-2026-12-07.md` | **The report (canonical)** — procedure, the money, every senator's package, what the sponsor gave back, and the limits of the record |
| `amendments.csv` | **The register** — 307 rows: time, senator, agency, item, action, amount as spoken, amount in pesos, disposition, verbatim quote, transcript block |
| `amendments_by_senator.csv` | gross increases, reductions and net ask per senator |
| `SENATE_S28_transcript_2026-12-07.md` / `.srt` | cleaned transcript, 621 timestamped segments |
| `data/amendments_raw.jsonl` | the register before validation — every row carries the quote it rests on |
| `data/project_attribution.csv` | the attempted join to the third-reading project annexes: 1,908 floor-inserted lines, **one** attributed |
| `data/portraits.json` | portrait manifest — file, source file, author, licence, source URL |
| `build_register.py` | validates every quote against the transcript, writes the CSVs |
| `make_notes_appendix.py` | regenerates the per-senator tables at the foot of the notes |
| `normalize_transcript.py` | idempotent ASR cleaning: senator and officer names, HGAB/GAB/DPWH/DOLE |
| `tools/attribute_projects.py` | the join attempt (place + exact amount + same agency layer) |
| `tools/fetch_portraits.py` | Wikimedia Commons fallback for portraits |
| `tools/import_senate_portraits.py` | imports the official Senate portraits downloaded by hand |
| `tools/site/senate_amendments.py` | builds the floor page: register, lump sums, insertions, cross-reference |
| `tools/site/senators.py` | builds the roster and the 22 per-senator pages |
| `tools/site/slugs.py` | senator URL slugs (surname-first, suffixes stripped) |
| `tools/site/places.py` | the six infrastructure asks read with no figure (marked ✓ in the by-senator tables) and the places senators named for infrastructure (Zubiri: Region 10, Bukidnon; Raffy Tulfo: Regions I, II, IV-A). `HOME` adds the home bases the office confirmed on 12 December 2026 for senators who named no place (Gatchalian: Valenzuela; Escudero: Sorsogon; both Cayetanos: Taguig and Pateros; Villanueva: Bulacan; Lapid: Pampanga; Padilla: Camarines Norte), shown in a separate home-base box with the DPWH amount each read anywhere. The senator pages show the Senate's floor-inserted DPWH projects located there, read from the site's `data/senate_3rd_project_districts.csv` and `district_infra_2027_districts.csv` (`senators.py --data`): where the projects went, not who proposed them |
| `tools/site/shell.html` | captured head/CSS from the FY2027 budget site, so pages cannot drift |

## The pipeline, as it was run

1. **Download the audio.** `yt-dlp -f bestaudio` — the installed 2022 build could
   not read the page (`Unable to extract uploader id`); `uv tool install yt-dlp`
   fixed it.
2. **Segment** into 1500-second windows (`segment_audio.py`), recording each
   segment's exact duration and mean volume.
3. **Transcribe** each segment with **FAL Wizper v3** (`fal_batch.py`):
   `chunk_level=segment`, `max_segment_len=29`, `merge_chunks=True`, language
   auto-detected so the Tagalog/English code-switch survives.
4. **Merge** to one timeline (`merge_transcript.py`), offsetting each segment by
   the summed duration of those before it.
5. **Normalise** the names (`normalize_transcript.py`), with a hit count per rule
   so a rule that stops firing can be deleted.
6. **Read the amendment period and write rows** into `data/amendments_raw.jsonl`,
   each with the verbatim quote it is based on.
7. **Validate and build** (`build_register.py`): every quote must appear in the
   transcript or nothing is written. Then `make_notes_appendix.py`.

The scripts that do steps 2–4 are in the media folder, not the repo, because they
read the audio:

```
~/Documents/TonchiVault/Hearings/Senate_S28/segment_audio.py
~/Documents/TonchiVault/Hearings/Senate_S28/fal_batch.py
~/Documents/TonchiVault/Hearings/Senate_S28/merge_transcript.py
```

## Two things the transcript does that the pipeline now handles

- **A suspension is a silent segment.** The 17:09 caucus left segment 1 at −91 dB,
  and Wizper hallucinated a single word ("you") over it. `merge_transcript.py`
  reads `volumes.json` and writes `[session suspended — no audio]` for any segment
  below −70 dB instead of printing the hallucination.
- **Repetition loops happen.** Block 485 of the raw transcript is one word repeated
  for four lines ("mga mga mga …") where Mark Villar's reading broke down. The
  register does not use that block; it is left visible in the transcript rather
  than silently repaired.

## What the register can and cannot say

- **Every row is quoted.** 307 of 307 quotes match the transcript verbatim at
  build time. To add a row you must paste the words that were said.
- **Amounts are as spoken**, kept in the original words (`amount_as_spoken`)
  beside a normalised peso figure. Where the ASR corrupted a figure the `note`
  column says so and names the reading that repairs it — Escudero's total comes
  out as "1.8 million. 574 billion" for what his itemised lines make ₱1.8574B.
- **Rollups are marked.** A senator's announced package total is excluded from the
  totals so the itemised lines beneath it are not counted twice.
- **Levels are not increments.** Where a senator asked for a *level* (PhilHealth at
  ₱100B, zero-balance billing at ₱3B), the increment over the stated baseline is
  what enters the totals, and `build_register.py` names the baseline.
- **No figure means no figure.** 249 rows carry an amount, 58 do not: 57
  amendments read for the record, plus the single row kept for Estrada, whose
  amendments were not entertained. Four senators never named a figure at all —
  Sotto, Lapid, Go and Estrada.
- **"Accepted" ≠ funded.** The committee's phrase for every member was "considered
  … subject to available fiscal space".

## What the transcript cannot say: who got which project

The Senate's third-reading annexes carry **1,908 project lines inserted at the
floor stage, ₱70.66B gross**, with place, office and amount — and **no senator
column**. `tools/attribute_projects.py` joins them to the register on the only
evidence both carry: a place name from what the senator actually said, a project
name containing that place, the same agency layer, and an amount that agrees **to
the peso**. Run over all 249 amount-bearing rows it attributes **one**:

> Erwin Tulfo — ₱80M — Santa Maria, Bulacan General Hospital, an HFEP line printed
> as "St a. Maria Bulacan General Hospit al" at exactly ₱80,000,000.

That is the whole harvest, and the reasons are structural: senators read programme
amounts ("₱1.9 billion for various infrastructure projects"), the annexes cover
only five layers (DPWH, FMR, HFEP, NIA, DepEd), 19% of DPWH's floor insertions are
lodged under NCR because anything ₱50M and up sits with Central Office, ₱80M is a
repeated line size, and the annex names are OCR-damaged. The Finance chair also
read a **DPWH letter of 29 November 2026, signed by Secretary Giovanni Lopez,
proposing ₱44.151B of agency-initiated projects** — at this stage the proposal is
the agency's and the senator sponsors a package, not a road.

## The infrastructure lump sums

Eleven figures were read aloud as lump sums over programmes, totalling **₱12.87B**
(₱12.72B of it DPWH) — Gatchalian ₱250M/₱2.6B/₱280M plus ₱150M for the Kalayaan
Island Group, Escudero ₱980M, Imee Marcos ₱2.606B, Raffy Tulfo ₱900M/₱1B/₱400M by
region, Ejercito ₱1.9B from LGU requests, A.P. Cayetano ₱1.8B (misspoken on the floor as "1.8 million"). Six more
senators put infrastructure amendments in with **no figure at all**. The floor page
lists them all with the verbatim words and a link to that second of the livestream.

## Portraits

The Senate's own site (`senate.gov.ph`, `web.` and `legacy.`) returns **403 to any
automated request** — from curl with a browser user agent and from a real browser
session. The official photographs are therefore obtained in one of two ways:

1. **Manual download** from the Senate site in a normal browser, then
   `tools/import_senate_portraits.py --src ~/Downloads`. This is the path the
   published pages use: 22 portraits, credited "Senate of the Philippines ·
   Official portrait · via senate.gov.ph".
2. **Wikimedia Commons**, via `tools/fetch_portraits.py`, which records the Commons
   file, licence and author per image. Used when a manual download is not
   available; the published set no longer depends on it.

Portrait files live with the site (`public/budget-2027/senators/img/<slug>.jpg`,
400px wide), not in this repo — only the manifest is committed, so the images can be
re-imported and re-credited at any time.

## Publishing

```
# floor page (register, lump sums, insertions, cross-reference)
python3 tools/site/senate_amendments.py \
  --out ~/Github/LagingPasulong/public/budget-2027/senate-amendments-2026.html

# the roster and the 22 senator pages
python3 tools/site/senators.py \
  --out ~/Github/LagingPasulong/public/budget-2027/senators \
  --data ~/Github/LagingPasulong/public/budget-2027/data

# data downloads
cp amendments.csv ~/Github/LagingPasulong/public/budget-2027/data/senate_amendments_s28.csv
cp amendments_by_senator.csv ~/Github/LagingPasulong/public/budget-2027/data/senate_amendments_s28_by_senator.csv
cp data/project_attribution.csv ~/Github/LagingPasulong/public/budget-2027/data/senate_floor_project_attribution.csv

# sitemap (lives in the website repo; run after any page is added or removed)
cd ~/Github/LagingPasulong && python3 tools/build_sitemap.py
```

The pages take their head and CSS from `tools/site/shell.html`, a captured copy of
the FY2027 budget site's stylesheet, so they cannot drift from the rest of the site.
`senate_amendments.py` cross-references
`budget-2027-ocr/Comparison/nep_house_senate_2027_departments.csv` (the General
Summary of Committee Report 131) when that file is present; without it the
cross-reference table is simply left out.

Every page adds its own `og:title`, `og:description`, `og:image` and
`twitter:card`, so a link posted to social media renders the senator's portrait and
name rather than a bare URL.

**Live at**
- https://laging.pasulong.cc/budget-2027/senate-amendments-2026.html — the floor
- https://laging.pasulong.cc/budget-2027/senators/ — the roster
- https://laging.pasulong.cc/budget-2027/senators/<surname>-<given>.html — one per senator

linked from the Senate landing page, the hub, the methods page — where this is named
as the one page whose figures are *as spoken* rather than read from a printed total —
and from the sitemap.

## Next

1. **The Senate's own uploaded amendments** — the Senate President undertook on the
   floor to publish every amendment organised by senator, linked to the DPWH, DA,
   NIA and DepEd documents, and the Finance chair said the committee report itself
   was already on the **Senate Budget Transparency Portal**. That upload is the
   authoritative source for the 57 rows that carry no amount, for the figures the
   ASR mangles, and for the project-level attribution this repo cannot make.
2. **The Senate Journal for Session No. 28**, which will carry the motions and the
   votes as text.
3. **The bicam's project lists.** The conference report was ratified on 23 December
   2026 and `budget-2027-ocr` has read its totals (`analysis/bicam/`), but it carries
   no DPWH project list, so how many of the floor insertions survived is not known.
4. **Two senators without pages.** Ronald dela Rosa and Rodante Marcoleta filed no
   amendment, so they have no page in a register built from the floor record. Their
   portraits are already downloaded if pages are wanted for them.
