# PR #3 Review: Repeat Monthly CSV Loading

## PR under review
- Repository: `sannanjan-na/Team-Project`
- PR: #3
- Title: Add repeat load regression test
- Author: `pari25csu395-sketch`

## Investigation

The repeat-load issue was independently reproduced. Loading the same two-row CSV twice resulted in four rows instead of the expected two.

An independent correction was implemented and tested in the review workspace.

## Correction implemented

The review implementation is isolated in this folder and includes:

- `monthly_loader_core.py`
- `Monthly_loader.py`
- `requirements.txt`
- `tests/test_team_project_repeat_load.py`

The core loader uses a SHA-256 content hash recorded in a DuckDB `load_manifest` table. When previously processed file content is encountered, the loader skips reloading it and records a `SKIPPED` run-log entry.

The loading operation uses a transaction, with rollback on failure.

The month-extraction regex was also corrected and checked against filenames using both underscore and hyphen separators.

## Test evidence

The two independent regression tests passed:

- Same CSV loaded twice does not create duplicate rows.
- Different CSV content is loaded as new rows.

The complete CivicPulse test suite also passed:

- Review regression tests: 2 passed.
- Existing CivicPulse tests: 25 passed.
- Total: 27 passed.

Command: `python -m pytest -v`

## Limitations and considerations

1. The manifest identifies previously processed content by file hash globally. Identical content from different source files or months may therefore be skipped.
2. A changed version of a previously loaded file has a different hash and is loaded as new data; it does not replace the earlier version.
3. File-level repeat-load protection is not the same as deduplication of complaint records across different files. Record-level deduplication requires a separate business key and rule.
4. The implementation should be reviewed against the team's expected month-level and source-file identity rules before production adoption.

## Scope and repository handling

This is an independent review artifact stored under `reviews/team-project-pr-3/` in the Bmodedata CivicPulse repository.

No CivicPulse application source files were intentionally changed for this review.

The correction was not pushed to the external Team-Project repository. The review branch is intended to preserve the investigation and test evidence in the reviewer's own repository.
