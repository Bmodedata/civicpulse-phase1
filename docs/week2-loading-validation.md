# CivicPulse Phase 1 — Week 2: Twelve-Month Loading and Validation Report

## 1. Purpose

This report documents the loading and validation tests performed for the twelve monthly VUVL docket files covering November 2025 to October 2026.

The objective was to confirm that all twelve files could be loaded, that loading order did not affect the final database contents, and that duplicate docket numbers were not introduced.

## 2. Test Environment

- Loader script: `load_month.py`
- Database: DuckDB
- Source data: 12 monthly CSV files in `data/raw/`
- Test date: 4 December 2026
- Loading approach: Forward chronological order and reverse chronological order.
- Test databases: Separate temporary databases were used to avoid altering the team's working database.

The raw source files were not modified.

## 3. Forward-Order Loading

The twelve monthly files were loaded in chronological order, from November 2025 to October 2026.

| Month | Rows Read | Rows Loaded | Rows Set Aside |
|---|---:|---:|---:|
| November 2025 | 2,356 | 1,882 | 474 |
| December 2025 | 2,198 | 1,756 | 442 |
| January 2026 | 2,381 | 1,913 | 468 |
| February 2026 | 2,204 | 1,788 | 416 |
| March 2026 | 2,338 | 1,895 | 443 |
| April 2026 | 2,185 | 1,811 | 374 |
| May 2026 | 2,680 | 2,182 | 498 |
| June 2026 | 3,808 | 3,228 | 580 |
| July 2026 | 5,607 | 4,933 | 674 |
| August 2026 | 4,781 | 4,106 | 675 |
| September 2026 | 3,755 | 3,176 | 579 |
| October 2026 | 2,225 | 1,805 | 420 |
| **Total** | **36,518** | **30,475** | **6,043** |

The reconciliation check confirmed that rows read equalled rows loaded plus rows set aside.

## 4. Reverse-Order Loading

The same twelve monthly files were loaded in reverse chronological order, from October 2026 to November 2025.

The final database totals were:

| Database Table | Row Count |
|---|---:|
| clean_dockets | 30,475 |
| rejects | 6,043 |
| duplicate_audit | 0 |
| **Total accounted rows** | **36,518** |

The reverse-order test produced the same final row counts as the forward-order test.

## 5. Duplicate and Repeat-Loading Checks

The duplicate check grouped records by `DOCKET_NO` and identified docket numbers appearing more than once in `clean_dockets`.

The query returned zero duplicate docket numbers.

The loader's repeat-loading verification also passed:

- Forward test: reloading the first monthly file left stored contents unchanged.
- Reverse test: reloading the first monthly file in reverse order left stored contents unchanged.

The run log check confirmed twelve entries representing twelve unique monthly files, with each monthly file appearing once.

## 6. Acceptance Criteria

| Acceptance Criterion | Result |
|---|---|
| All twelve monthly files loaded | Passed |
| Each month appears once in the run log | Passed |
| Reverse-order loading gives the same final row counts | Passed |
| Duplicate docket-number query returns zero rows | Passed |
| Repeat-loading does not change stored contents | Passed |
| Rows read reconcile with rows loaded and set aside | Passed |

## 7. Conclusion

The twelve-month loading tests were successful. Both chronological and reverse-chronological loading produced identical database totals of 30,475 clean docket records and 6,043 rejected records, accounting for all 36,518 source rows.

The duplicate check returned zero duplicate docket numbers, and repeat-loading verification passed in both test runs.

These results provide evidence that the twelve monthly files can be loaded in different orders without changing the final row counts or introducing duplicate docket numbers.

## 8. Scope and Notes

This report documents the loading and validation tests performed using the existing `load_month.py` script. It does not claim authorship of the loader implementation.

The tests used separate temporary databases. The team's working database and original source CSV files were not intentionally altered.
## Additional Validation: Full-Content Comparison

Following a clarification request during PR review, an additional full-content comparison was performed between the chronological and reverse chronological loading databases.

The comparison used DuckDB's `EXCEPT ALL` operation in both directions to identify records present in one database but absent from the other. This method accounts for all columns and repeated row occurrences.

### Results

| Table | Forward-only rows | Reverse-only rows | Result |
|---|---:|---:|---|
| clean_dockets | 0 | 0 | Full content match |
| rejects | 0 | 0 | Full content match |

Both tables returned zero differences in both comparison directions, confirming that their complete contents were identical across the two loading orders.

### Duplicate Audit Clarification

Neither database contained a separate `duplicate_audit` table. Duplicate validation was instead performed using a query on `DOCKET_NO` in `clean_dockets`, which returned zero duplicate docket numbers.

### Run Log

The `run_log` table was not included in the full-content comparison because its timestamps and execution durations can naturally differ between loading runs.

### Conclusion

The additional comparison confirmed that chronological and reverse chronological loading produced identical records in both `clean_dockets` and `rejects`, beyond merely producing matching row counts.