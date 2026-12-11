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
  day.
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
| `build_register.py` | validates every quote against the transcript, writes the CSVs |
| `make_notes_appendix.py` | regenerates the per-senator tables at the foot of the notes |
| `normalize_transcript.py` | idempotent ASR cleaning: senator and officer names, HGAB/GAB/DPWH/DOLE |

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
  column says so and names the reading that repairs it.
- **Rollups are marked.** A senator's announced package total is excluded from the
  totals so the itemised lines beneath it are not counted twice.
- **Levels are not increments.** Where a senator asked for a *level* (PhilHealth at
  ₱100B, zero-balance billing at ₱3B), the increment over the stated baseline is
  what enters the totals, and `build_register.py` names the baseline.
- **"Accepted" ≠ funded.** The committee's phrase for every member was "considered
  … subject to available fiscal space".

## Publishing

```
python3 tools/site/senate_amendments.py \
  --out ~/Github/LagingPasulong/public/budget-2027/senate-amendments-2026.html
cp amendments.csv ~/Github/LagingPasulong/public/budget-2027/data/senate_amendments_s28.csv
cp amendments_by_senator.csv ~/Github/LagingPasulong/public/budget-2027/data/senate_amendments_s28_by_senator.csv
```

The page takes its head and CSS from `tools/site/shell.html`, a captured copy of the FY2027
budget site's stylesheet, so it does not drift from the other pages. It cross-references
`budget-2027-ocr/Comparison/nep_house_senate_2027_departments.csv` (the General Summary of
Committee Report 131) when that file is present; without it the cross-reference table is
simply left out.

**It is live at** https://laging.pasulong.cc/budget-2027/senate-amendments-2026.html, linked
from the Senate landing page, the hub's "Start here", and the methods page — where it is
named as the one page whose figures are *as spoken* rather than read from a printed total.

## Next

1. **The Senate's own uploaded amendments** — the Senate President undertook on the
   floor to publish every amendment organised by senator, linked to the DPWH, DA,
   NIA and DepEd documents, and the Finance chair said the committee report itself
   was already on the **Senate Budget Transparency Portal**. That upload is the
   authoritative source for the 57 rows that carry no amount and for the figures
   the ASR mangles. As of 10 December the Senate had not yet published its final
   approved version.
2. **The Senate Journal for Session No. 28**, which will carry the motions and the
   votes as text.
3. **Join to `budget-2027-ocr`** — `Comparison/senate_cr131_*` holds the CR 131
   baseline these amendments were filed against, so a row here can be expressed as
   "CR 131 + this senator's amendment".
4. **Third reading (10 December 2026)** and the Bicam report, which decide how much
   of this survived.
