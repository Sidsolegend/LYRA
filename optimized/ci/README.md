# `optimized/ci/` — CI workflow (not yet wired to GitHub)

This folder holds a GitHub Actions workflow that runs the 38-test suite in
`optimized/tests/` on every push and pull request. GitHub Actions only reads
workflow files from `.github/workflows/` at the repo root — a file sitting
in `optimized/ci/` is inert until a human copies it there. That copy step is
intentionally left as a manual, reviewable action rather than done by this
repo's tooling (see the repo-wide "add-only inside optimized/" rule this
folder was written under).

## How to enable it

From the repo root (`LYRA/`):

```bash
mkdir -p .github/workflows
cp optimized/ci/github-actions-tests.yml .github/workflows/tests.yml
git add .github/workflows/tests.yml
git commit -m "ci: run pytest optimized/tests/ on push and PR"
git push
```

After the first push, check the **Actions** tab on GitHub to confirm the
`LYRA tests` workflow ran and passed.

## What it runs

```bash
python3 -m pytest optimized/tests/ -q
```

from a full checkout of the repo (both `optimized/` and `research/` are
required — the tests import `research/lyra_ml.py` and read
`research/lyra_multisubject.csv`, the committed 419-row gesture dataset).
This is the same command documented in `optimized/README.md` and used
throughout `optimized/reviews/` (e.g. RISKS.md T6: "every dataset append ->
re-run pytest + harness"); the workflow just automates running it.

## Badge

Once the workflow file lives at `.github/workflows/tests.yml` on the
`main` branch, this badge will render live status (replace the path only if
the workflow file is renamed):

```markdown
[![LYRA tests](https://github.com/Sidsolegend/LYRA/actions/workflows/tests.yml/badge.svg)](https://github.com/Sidsolegend/LYRA/actions/workflows/tests.yml)
```

Suggested placement: the top of the root `README.md` (or
`README_PROPOSED.md`, since that file is the drop-in replacement candidate —
see `optimized/reviews/ROADMAP.md` item 2), directly under the title, before
the project description.

## Notes

- The workflow does not need a `requirements.txt`: the classifier, feature
  extraction, and LOSO harness under test are deliberately Python
  stdlib-only (no numpy/pandas/scikit-learn — see
  `optimized/guidebook/04_lyra_ml.md` and `research/lyra_ml.py`'s own
  docstring), so `pytest` is the only dependency the job installs.
- This file was added under `optimized/` per the add-only rule for this
  folder; it does not modify anything outside `optimized/`, and nothing
  runs on GitHub until the copy step above is done by a human.
