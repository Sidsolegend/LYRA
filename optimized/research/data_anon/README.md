# Anonymized research data

**Source of truth:** `research/lyra_multisubject.csv` (untouched by this
directory — nothing under `optimized/` ever edits files outside itself).
This directory holds a copy with the `subject` column relabeled, for linking
from a public portfolio/paper artifact instead of the family-name original.

Addresses `optimized/admissions/REPO_POLISH.md` item #6.

## Files

- `lyra_multisubject_anon.csv` — byte-identical to
  `research/lyra_multisubject.csv` except the `subject` column values are
  remapped `mama→B`, `me→A`, `papa→C`, `D→D`. All 420 rows (419 data +
  header) preserved, in original order; every other column untouched.

## Mapping and why it's this one, not an arbitrary A/B/C/D

The letters are **not assigned in CSV appearance order** — they were chosen
to match the letters already used in prose in `paper/lyra_paper_draft.md`
§5.1 and `optimized/paper/PAPER_VERIFICATION.md`, so the anonymized CSV
doesn't introduce a *second*, contradicting A/B/C scheme:

| Anon ID | Original subject | Role (from the paper) | Table 5.1 twist recall |
|---|---|---|---|
| A | `me` | developer | 91% |
| B | `mama` | family participant, recognition-limited twist | 58% |
| C | `papa` | family participant, anatomy-limited twist | 19% |
| D | `D` | flick-only export, excluded from LOSO, extra flick evidence | 94% (flick) |

This mapping is derived from cross-referencing per-subject twist accuracy in
`optimized/reviews/PAPER_VERIFICATION.md` ("held-out mama twist: 58%... held-out
papa twist: 19%") against the paper's Table 5.1 (A=91%, B=58%, C=19%), not
guessed.

## Privacy note

`optimized/reviews/ADMISSIONS_REVIEW.md` §3 recommends anonymizing the CSV
**and keeping the real-name mapping private**. This README currently states
that mapping in plain text for the author's own future reference (e.g. to
regenerate the anon file if the source CSV changes). If this directory is
published as part of a public repo/portfolio, either:

- delete or redact the mapping table above before publishing, or
- keep this README local (e.g. `.gitignore` it) and publish only
  `lyra_multisubject_anon.csv`.

The anonymized CSV itself contains no names, so it is safe to publish on its
own; this README is the only file that re-links identity, by construction.

## Regenerating

```bash
awk -F, 'BEGIN{OFS=","} NR==1{print; next}
  { if($1=="me") $1="A"; else if($1=="mama") $1="B";
    else if($1=="papa") $1="C"; else if($1=="D") $1="D"; print }' \
  research/lyra_multisubject.csv > optimized/research/data_anon/lyra_multisubject_anon.csv
```

`research/lyra_log.csv` (the other tracked research CSV) has no subject
column — it is single-subject and needs no anonymized copy.
