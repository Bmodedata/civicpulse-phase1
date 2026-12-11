
# CivicPulse Phase 1 — Measure Definitions and Calculation Rules

## 1. Purpose

This document defines the five business measures for CivicPulse Phase 1 and records the agreed rules to be applied when calculating them.

All five measures must use the same validated dataset and processing rules as the Streamlit dashboard. Each measure must have a reproducible saved query, and its recorded value must match the corresponding dashboard value.

## 2. Common Processing Rules

### 2.1 Dataset and exclusions

- Use the same validated dataset as the dashboard.
- Exclude rows marked TEST from all measures.
- Exclude billing complaints and new-connection complaints from all measures.
- Preserve source files unchanged.
- Retain rejected records with their reason codes in accordance with the validation and loading design.

### 2.2 Planned shutdowns

- Include planned-shutdown dockets in the Volume measure.
- Exclude planned-shutdown dockets from performance measures, including restoration-time and SLA calculations.
- Exclude planned-shutdown dockets from the Open Backlog measure.

### 2.3 Docket identity

- Apply the agreed docket identity rule consistently when counting records.
- Use the distinct combination of docket number and subdivision where required to avoid counting the same docket-subdivision record more than once.

### 2.4 Timestamp handling

- Preserve original source timestamps.
- The August 2026 export contains UTC timestamps.
- Convert August timestamps to Indian Standard Time (IST) by adding 5 hours and 30 minutes during processing.
- Use the converted August timestamps for time-based calculations.
- Do not manually alter the original CSV files.
- Preserve the original UTC values for traceability.
- Apply the BRD rule that a docket belongs to the month in which it was logged.

### 2.5 Shift-change closure flag

For no-supply dockets, flag records whose CLOSED_AT time is exactly:

- 00:00 IST
- 08:00 IST
- 16:00 IST

The client has confirmed that these timestamps may represent batch closure rather than the actual restoration time.

Report relevant performance figures both including and excluding these flagged no-supply dockets. Do not describe CLOSED_AT as a verified actual restoration timestamp.

## 3. The Five Business Measures

### 3.1 Volume

**Definition:** Counts the number of distinct eligible docket records in the dataset.

Calculation rules:
- Count distinct docket number and subdivision combinations.
- Exclude TEST, billing and new-connection records.
- Include planned-shutdown dockets.
- Apply the agreed validation and duplicate-handling rules.

**Unit:** Number of dockets.

### 3.2 Median Time to Close

**Definition:** Calculates the median elapsed time, in hours, between docket logging and closure for valid closed dockets.

Calculation rules:
- Use valid closed dockets with valid logging and closure timestamps.
- Calculate elapsed time using the processed IST timestamps.
- Exclude planned-shutdown, TEST, billing and new-connection records.
- Report the result including and excluding flagged no-supply shift-change closures.
- Retain the original timestamps for traceability.

**Unit:** Hours.

### 3.3 P90 Time to Close

**Definition:** Calculates the 90th percentile of elapsed closure time, in hours, for valid closed dockets.

Calculation rules:
- Use the same eligible closed-docket population and timestamp rules as Median Time to Close.
- Calculate the 90th percentile of elapsed closure times.
- Exclude planned-shutdown, TEST, billing and new-connection records.
- Report the result including and excluding flagged no-supply shift-change closures.
- Document the percentile calculation method used so the result can be reproduced.

**Unit:** Hours.

### 3.4 Open Backlog

**Definition:** Counts eligible dockets that remain open or in progress and have not been closed at the reporting cut-off.

Calculation rules:
- Count distinct docket number and subdivision combinations.
- Include dockets with OPEN or IN PROGRESS status.
- Exclude records with a valid closure timestamp.
- Exclude planned-shutdown, TEST, billing and new-connection records.
- Apply the August timestamp conversion where relevant.
- For daily reporting, calculate the backlog as at the end of each reporting day.

**Unit:** Number of open dockets.

### 3.5 Share Closed Within Allowed Time

**Definition:** Calculates the percentage of eligible closed dockets restored within the applicable urban or rural restoration standard.

Calculation:

Share within allowed time (%) =
(Number of eligible closed dockets within the applicable target / Total eligible closed dockets) × 100

Calculation rules:
- Use eligible closed dockets only.
- Exclude planned-shutdown, TEST, billing and new-connection records.
- Apply the applicable complaint-category target.
- Apply the urban or rural standard according to the approved subdivision classification.
- Agricultural (AG) consumers receive the rural restoration standard regardless of their subdivision.
- Hingna, Kamptee and Butibori are classified as rural for restoration-standard calculations.
- Flag missing or unrecognised complaint categories and exclude them from the SLA calculation. Report these separately.
- Flag no-supply shift-change closures and report SLA results both including and excluding those records.
- Do not silently assign an urban or rural classification where the approved mapping is unavailable.

**Unit:** Percentage, reported to one decimal place.

## 4. Restoration Targets

The following targets are taken from the client targets file.

| Complaint category | Urban (hours) | Rural (hours) |
|---|---:|---:|
| No Supply | 4 | 24 |
| Line Snapped | 6 | 24 |
| Transformer | 24 | 48 |
| Voltage | 240 | 240 |
| Meter | 168 | 360 |
| Street Light | 72 | 168 |

## 5. Subdivision and Consumer Classification

- Hingna, Kamptee and Butibori are rural for restoration-standard calculations.
- Agricultural (AG) consumers receive the rural standard regardless of subdivision.
- Apply the approved urban/rural classification for all other subdivisions.
- Do not infer missing classifications.
- Records without a subdivision must be handled in accordance with the BRD's Unallocated reporting rule rather than silently dropped.

**Outstanding verification:** Confirm that the complete classification mapping for all 14 subdivisions is available and consistently applied in the analytical dataset.

## 6. Reporting and Rounding

- Report restoration-time measures in hours.
- Report percentages to one decimal place.
- Report time-based statement figures to two decimal places where applicable.
- Clearly identify whether a performance figure includes or excludes flagged no-supply shift-change closures.
- Keep the numerator and denominator available for percentage measures.

## 7. Reproducibility and Review Requirements

For each of the five measures:

1. Record the calculated value used for the dashboard.
2. Save the SQL query or reproducible calculation used to obtain the value.
3. Ensure the query uses the same validated dataset and filters as the dashboard.
4. Execute the saved query and verify that its result matches the recorded dashboard value.
5. Retain the calculation output and document any relevant exclusions.

For the Share Closed Within Allowed Time measure, retain both the result including flagged no-supply shift-change closures and the result excluding them.

The client may select any three of the five measures for review. All five must therefore have recorded values and reproducible queries ready.

## 8. Outstanding Checks and Limitations

Before final review:

- Verify the approved urban/rural classification mapping for all 14 subdivisions.
- Confirm that the validated dataset used by the queries is the same dataset used by the dashboard.
- Verify that August timestamps are converted exactly once.
- Confirm that planned-shutdown, TEST, billing and new-connection exclusions are applied consistently.
- Confirm that the shift-change flag is applied only to the relevant no-supply records.
- Verify that every saved query reproduces its recorded dashboard value.
- Retain the limitation that CLOSED_AT may represent batch closure rather than actual restoration time until an alternative authoritative timestamp is confirmed.

---

**Document status:** Working measure specification for Week 3 review. Client clarifications are recorded above; implementation and team review should be verified before final sign-off.

## Data availability and operationalisation of exclusions

The agreed business definitions identify TEST, billing and new-connection records for exclusion from all measures. Planned shutdown records are to be included in Volume but excluded from performance measures and Open Backlog.

However, inspection of the validated `clean_dockets.parquet` warehouse found no dedicated field or identifiable value in `reason_code`, `MODE`, `NATURE`, `nature_clean` or `correction_note` that reliably identifies these categories.

Consequently, these exclusion rules cannot currently be applied or independently verified from the available warehouse fields. No records have been silently classified or excluded on this basis. The relevant exclusions remain pending a suitable source field, classification rule or client-provided identification.

Review figures calculated from the current warehouse must therefore be described as warehouse-based figures, subject to this limitation. This does not change the agreed business definitions.

## Reproducible review figures — Week 3 Step 4

Source: `data/warehouse/clean_dockets.parquet`
Saved queries: `sql/review_queries.sql`
Timestamp basis: processed IST timestamps (`logged_ts` and `closed_ts`).
Default dashboard filter: Unallocated subdivisions excluded.

### Recorded figures

| Measure | Including batch-closed | Excluding batch-closed |
|---|---:|---:|
| Volume | 29,240 | 26,954 |
| Median time to close (hours) | 10.30 | 9.38 |
| P90 time to close (hours) | 66.12 | 73.49 |
| Open backlog | 2,465 | 2,465 |

### SLA figures and sensitivity

| Calculation | Including shift-change closures | Excluding shift-change closures |
|---|---:|---:|
| Current dashboard mapping | 56.97% | 60.12% |
| AG rural-rule comparison | 59.65% | 62.62% |

Shift-change closures are identified using exact IST closure times of 00:00, 08:00 and 16:00.

### Reproduction and interpretation notes

The five saved SQL sections execute successfully against the validated Parquet warehouse. The baseline figures reproduce the dashboard validation report:

- Volume: 29,240.
- Median time to close: 10.30 hours.
- P90 time to close: 66.12 hours.
- Open backlog: 2,465.
- Current dashboard SLA: 56.97%.

The AG rural-rule figures are sensitivity comparisons, not formally approved replacement dashboard figures. The complete subdivision classification and six SLA target approvals remain provisional.

Batch-closure sensitivity figures are also recorded separately. Open backlog is unchanged between the two batch scenarios.

The written docket-identity definition specifies docket number plus subdivision, whereas the current dashboard Volume calculation counts distinct docket numbers. This definition requires alignment before final approval.

TEST, billing, new-connection and planned-shutdown exclusions remain unimplemented because the inspected warehouse fields do not reliably identify these categories. The recorded results must therefore be interpreted subject to the data-availability limitation documented above.

## Reproducible review figures — Week 3 Step 4

Source: `data/warehouse/clean_dockets.parquet`
Saved queries: `sql/review_queries.sql`
Timestamp basis: processed IST timestamps (`logged_ts` and `closed_ts`).
Default dashboard filter: Unallocated subdivisions excluded.

### Recorded figures

| Measure | Including batch-closed | Excluding batch-closed |
|---|---:|---:|
| Volume | 29,240 | 26,954 |
| Median time to close (hours) | 10.30 | 9.38 |
| P90 time to close (hours) | 66.12 | 73.49 |
| Open backlog | 2,465 | 2,465 |

### SLA figures and sensitivity

| Calculation | Including shift-change closures | Excluding shift-change closures |
|---|---:|---:|
| Current dashboard mapping | 56.97% | 60.12% |
| AG rural-rule comparison | 59.65% | 62.62% |

Shift-change closures are identified using exact IST closure times of 00:00, 08:00 and 16:00.

### Reproduction and interpretation notes

The five saved SQL sections execute successfully against the validated Parquet warehouse. The baseline figures reproduce the dashboard validation report:

- Volume: 29,240.
- Median time to close: 10.30 hours.
- P90 time to close: 66.12 hours.
- Open backlog: 2,465.
- Current dashboard SLA: 56.97%.

The AG rural-rule figures are sensitivity comparisons, not formally approved replacement dashboard figures. The complete subdivision classification and six SLA target approvals remain provisional.

Batch-closure sensitivity figures are also recorded separately. Open backlog is unchanged between the two batch scenarios.

The written docket-identity definition specifies docket number plus subdivision, whereas the current dashboard Volume calculation counts distinct docket numbers. This definition requires alignment before final approval.

TEST, billing, new-connection and planned-shutdown exclusions remain unimplemented because the inspected warehouse fields do not reliably identify these categories. The recorded results must therefore be interpreted subject to the data-availability limitation documented above.

## Reproducible review figures — Week 3 Step 4

**Source:** `data/warehouse/clean_dockets.parquet`  
**Saved queries:** `sql/review_queries.sql`  
**Timestamp basis:** Processed IST timestamps (`logged_ts` and `closed_ts`).  
**Default dashboard filter:** Unallocated subdivisions excluded.

### Recorded figures

| Measure | Including batch-closed | Excluding batch-closed |
|---|---:|---:|
| Volume | 29,240 | 26,954 |
| Median time to close (hours) | 10.30 | 9.38 |
| P90 time to close (hours) | 66.12 | 73.49 |
| Open backlog | 2,465 | 2,465 |

### SLA figures and sensitivity

| Calculation | Including shift-change closures | Excluding shift-change closures |
|---|---:|---:|
| Current dashboard mapping | 56.97% | 60.12% |
| AG rural-rule comparison | 59.65% | 62.62% |

Shift-change closures are identified using exact IST closure times of 00:00, 08:00 and 16:00.

### Reproduction and interpretation notes

The five saved SQL sections execute successfully against the validated Parquet warehouse. The baseline figures reproduce the dashboard validation report:

- Volume: 29,240.
- Median time to close: 10.30 hours.
- P90 time to close: 66.12 hours.
- Open backlog: 2,465.
- Current dashboard SLA: 56.97%.

The AG rural-rule figures are sensitivity comparisons, not formally approved replacement dashboard figures. The complete subdivision classification and six SLA target approvals remain provisional.

Batch-closure sensitivity figures are also recorded separately. Open backlog is unchanged between the two batch scenarios.

The written docket-identity definition specifies docket number plus subdivision, whereas the current dashboard Volume calculation counts distinct docket numbers. This definition requires alignment before final approval.

TEST, billing, new-connection and planned-shutdown exclusions remain unimplemented because the inspected warehouse fields do not reliably identify these categories. The recorded results must therefore be interpreted subject to the data-availability limitation documented above.
