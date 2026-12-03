# CivicPulse Phase 1 — Data Validation and Loading Design

## 1. Purpose
This document describes the validation, rejection handling, traceability and reconciliation approach for CivicPulse Phase 1.

## 2. Data Sources
- 12 monthly docket CSV files covering November 2025 to October 2026.
- One separate target file: VUVL_dockets_targets.csv.
- Expected monthly source rows: 36,518.
- Target records: 6.

Original source files must remain unchanged.

## 3. Processing Architecture
1. Original monthly CSV files.
2. Swetha's ingestion, validation and cleaning process.
3. Rejected-record retention and duplicate auditing.
4. Anubha's analytical warehouse.
5. Analytics, dashboard, monthly statements and findings.

The warehouse should consume validated records rather than independently reintroducing unvalidated source data.

## 4. Validation and Rejection Handling

Records that fail validation or fall outside the agreed reporting scope are retained in the rejects table with reason codes.

| Reason code | Meaning |
|---|---|
| ERR_MISSING_DOCKET_NO | Required docket identifier is missing |
| ERR_CLOSED_BEFORE_OPEN | Closure timestamp precedes logging timestamp |
| WARN_DUPLICATE_DOCKET | Duplicate record set aside during duplicate handling |
| EXCL_OUT_OF_SCOPE | Complaint is outside reporting scope |
| EXCL_TEST_ROW | Test record excluded from reporting |

Billing and new-connection complaints are examples of out-of-scope records under the current requirements.

## 5. Traceability and Privacy

Rejected records retain:
- Original non-PII docket fields.
- source_file: originating CSV filename.
- source_row_num: original source row number.
- reason_code: reason the record was set aside.
- Parsed timestamps where available.

Consumer names and contact numbers must not be retained in clean or rejected analytical records.

Corrections should be traceable through the loader's correction information.

## 6. Duplicate Handling

The same complaint reported through multiple channels must count as one docket.

The loader consolidates reported modes and determines which record is retained in clean_dockets.

Superseded clean records are preserved in duplicate_audit.

A duplicate set aside in rejects must not be counted as a separate complaint in analytical reporting.

Repeat loading must not create additional duplicate records or change previously stored results.

## 7. Row Reconciliation

For each source file:

Rows read = Clean records loaded + Rows set aside.

The duplicate audit contains historical superseded records. It must not automatically be added to clean and rejected counts because this can double-count records.

## 8. November 2025 Verification — Initial Pre-Fix Test

Test file: VUVL_dockets_2025_11.csv

| Measure | Result |
|---|---:|
| Source rows read | 2,356 |
| Clean records loaded | 1,878 |
| Rows set aside | 478 |
| Duplicate audit records | 0 |
| Reconciliation | 2,356 |
| Repeat-load test | PASS |

Reconciliation: 1,878 + 478 = 2,356.

### Rejection breakdown

| Reason code | Records |
|---|---:|
| EXCL_OUT_OF_SCOPE | 380 |
| WARN_DUPLICATE_DOCKET | 74 |
| ERR_CLOSED_BEFORE_OPEN | 14 |
| EXCL_TEST_ROW | 10 |
| Total | 478 |

### Privacy verification

Database inspection confirmed that neither clean_dockets nor rejects contained CONSUMER_NAME or CONTACT columns.

These results apply to the November test only, not all 12 monthly files.

## 9. Outstanding Verification

1. Verify rejection reasons and row reconciliation across all 12 monthly files.
2. Test duplicate handling across different monthly files and reporting modes.
3. Verify repeat-load stability for clean records, rejects and duplicate audit.
4. Confirm historical run logs are preserved during schema changes.
5. Verify the August UTC-to-IST correction against the source specification.
6. Confirm warehouse integration uses validated records and excludes PII.
7. Reconcile category names and subdivision values, including Unallocated.
8. Confirm official SLA target hours against the approved BRD and client target file.

## 10. Acceptance Principles

- No silent deletion of source records.
- Original raw files remain unchanged.
- Every set-aside record has a traceable reason.
- Personal consumer information is excluded from analytical records.
- Duplicate complaints are not counted as separate complaints.
- Repeat ingestion does not create duplicates or lose records.
- Row reconciliation is demonstrable.
- The warehouse uses validated data and approved client targets.

Document status: Initial Week 2 design documentation, based on the November 2025 verification and current implementation inspection.

## 11. November Validation — Post-Fix Verification

Following correction of the in-file duplicate detection logic, the November 2025 file was tested again using the isolated review database.

| Measure | Post-fix result |
|---|---:|
| Raw rows read | 2,356 |
| Clean rows loaded | 1,882 |
| Rows set aside | 474 |
| Duplicate audit rows | 0 |
| Rows accounted for (loaded + set aside) | 2,356 |

The row reconciliation passed: 1,882 + 474 = 2,356.

The duplicate detection correction ensures that excluded TEST rows are not treated as valid prior occurrences when checking for duplicate docket numbers.

Four previously affected valid complaints were verified in `clean_dockets`:
- VU101044 — No Supply - Area
- VU101279 — METER
- VU102504 — NO SUPPLY
- VU103369 — VOLTAGE

Post-fix rejection breakdown:

| Reason code | Rows |
|---|---:|
| ERR_CLOSED_BEFORE_OPEN | 14 |
| EXCL_OUT_OF_SCOPE | 380 |
| EXCL_TEST_ROW | 10 |
| WARN_DUPLICATE_DOCKET | 70 |
| **Total** | **474** |

The repeat-load verification also passed. This confirms the November test results after the duplicate-detection correction. It does not, by itself, establish that all twelve monthly files have passed validation.

## 12. November Reject Traceability Verification

The 474 rows set aside during the November 2025 test were checked for source traceability.

| Check | Result |
|---|---:|
| Total rejected rows | 474 |
| Missing source filename | 0 |
| Missing source row number | 0 |
| Missing reason code | 0 |

All rejected records retained their source filename, source row number and reason code.

The rejection breakdown was also verified by source file and reason code. All 474 records belonged to VUVL_dockets_2025_11.csv.

This confirms reject traceability for the November test only. The same checks must be performed for the remaining monthly files.
## 13. November Complete Source-Row Accounting

A final cross-table check was performed to confirm that no original November source row appeared in both clean_dockets and rejects.

| Check | Result |
|---|---:|
| Clean records | 1,882 |
| Rejected records | 474 |
| Combined records | 2,356 |
| Distinct source-row references | 2,356 |
| Cross-table duplicate references | 0 |

The combined output contained 2,356 records with 2,356 distinct source-row references. No source row appeared in both output tables.

This confirms that every November source row is represented exactly once across the clean and rejected outputs.

This verification applies to November 2025 only.


## 14. Controlled Invalid-Timestamp Reject Test

A one-row synthetic CSV was created in a temporary test folder using a valid November complaint as the source. Only its LOGGED_AT value was changed to the invalid value NOT_A_REAL_DATE. The original monthly CSV was not modified.

| Check | Result |
|---|---:|
| Rows read | 1 |
| Rows loaded | 0 |
| Rows rejected | 1 |
| Clean records in test database | 0 |
| Rejected records in test database | 1 |
| Accounted rows | 1 |

The rejects table was queried directly and returned:

| Field | Result |
|---|---|
| DOCKET_NO | VU101044 |
| reason_code | ERR_UNPARSEABLE_TS |
| source_file | reject_test.csv |
| source_row_num | 1 |

This confirms that a record with an unparseable logging timestamp is preserved in the rejects table with its reason code and source traceability, rather than silently dropped or loaded as a clean record.

The test used a separate temporary database and input file. It did not alter the original raw data or November review database.