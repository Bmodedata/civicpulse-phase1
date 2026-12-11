# Week 3 — Parquet Dashboard Integration and Validation

## Purpose

The Streamlit dashboard now reads the shared warehouse Parquet exports directly instead of requiring a local DuckDB database file at runtime.

This preserves Swetha's existing dashboard layout and the approved `measures.py` calculations.

## Dashboard data sources

| Dataset | Runtime source | Expected rows |
|---|---|---:|
| Clean dockets | `data/warehouse/clean_dockets.parquet` | 30,475 |
| Rejects | `data/warehouse/rejects.parquet` | 6,043 |
| Ingestion run log | `data/warehouse/run_log.parquet` | 12 |
| SLA targets | `VUVL_dockets_targets.csv` | 6 |
| Rejects summary | `rejects_summary.csv` | Supporting CSV |

The dashboard uses DuckDB to query the Parquet files. Its default warehouse directory is `data/warehouse`; this can be overridden with `CIVICPULSE_WAREHOUSE_DIR`.

No `duplicate_audit.parquet` export is currently included. The dashboard therefore retains the duplicate-audit metric with an empty dataset rather than inventing or deriving duplicate-audit records.

The agricultural-consumer SLA rule (CL-005) recognises the source column `CONS_CAT`.

## Validation performed

### 1. Syntax and automated tests

- `python -m py_compile dashboard.py measures.py` — passed.
- `pytest -q` — 20 passed.

### 2. Parquet-to-DuckDB baseline comparison

The Parquet exports were compared with the corresponding tables in `civicpulse_12month.duckdb` using `EXCEPT ALL` in both directions.

| Dataset | Parquet rows | DuckDB rows | Parquet-only | DuckDB-only |
|---|---:|---:|---:|---:|
| clean_dockets | 30,475 | 30,475 | 0 | 0 |
| rejects | 6,043 | 6,043 | 0 | 0 |
| run_log | 12 | 12 | 0 | 0 |

All three datasets matched exactly.

### 3. Dashboard runtime check

The dashboard was launched with:

`streamlit run dashboard.py`

No `CIVICPULSE_DB_PATH` was set. The dashboard loaded its data from the shared Parquet directory.

The displayed KPI values matched the previous DuckDB-backed dashboard:

| KPI | Value |
|---|---:|
| Total dockets | 29,240 |
| Median time to close | 10.30 hours |
| P90 time to close | 66.12 hours |
| Open backlog | 2,465 |
| Within allowed SLA | 57.0% |

The batch sensitivity comparison also loaded successfully:

| Cohort | Volume | Median hours | P90 hours | Open backlog | SLA |
|---|---:|---:|---:|---:|---:|
| Including batch-closed | 29,240 | 10.30 | 66.12 | 2,465 | 56.97% |
| Excluding batch-closed | 26,954 | 9.38 | 73.49 | 2,465 | 60.12% |

## Outstanding business confirmation

The current subdivision classification and SLA target assumptions still require formal confirmation by the client. In particular, the Urban / Pending Mapping classification must not be treated as an approved final classification.

This integration changes the dashboard data-loading source; it does not change the business definitions, SLA targets, or approved measure calculations.

## Handoff status

The Parquet-backed dashboard integration and baseline comparison are complete. The Week 3 business-definition review and reproducible review figures remain with Habeeb as the next sequential activity.
