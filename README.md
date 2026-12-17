# CivicPulse Phase 1

## Project
Data Foundation and Service Analytics.

## Environment
- Python 3.11+
- DuckDB for data loading and warehouse tables
- Parquet for analytical warehouse exports
- pandas for data processing
- Streamlit for the interactive dashboard
- Docker (deployment environment)

## Setup

Create and activate the virtual environment:

    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1

Install dependencies:

    pip install -r requirements.txt

## Run the pipeline

    python pipeline.py

The pipeline rebuilds the 12-month dataset from the raw CSV sources, validates the database and Parquet outputs, checks for retained consumer names and contact values, runs the automated tests, and publishes validated outputs. Raw source files are not modified.

## Team Role Split & Responsibilities

| Module | Lead | Support / Collaborator | What This Role Actually Does |
| :--- | :--- | :--- | :--- |
| **Loader** | Adebola Bakare | — | Ingests the 12 monthly CSV docket files and targets file into the pipeline safely (without creating duplicates), drops personal names/phone numbers (`CONSUMER_NAME`, `CONTACT`), adjusts August 2026 UTC timestamps to IST (+5:30), and generates a load run log. |
| **Checks** | Adebola Bakare | — | Validates every row for valid dates (`CLOSED_AT >= LOGGED_AT`), valid complaint categories, and known subdivisions; quarantines broken rows with explicit reason codes (`rows_read = rows_loaded + rows_set_aside`), maps blank subdivisions to `"Unallocated"`, and excludes `TEST`, billing, and new-connection rows. |
| **Warehouse** | Anubha Chaturvedi | Team | Organizes the cleaned Parquet data into structured DuckDB SQL tables (complaints, categories, subdivisions, calendar, and daily backlog snapshots) so all metrics come from a single source of truth. |
| **Measures** | Swetha R | Folorunso Habeebullahi Taye | Writes the core business logic to group feeder fault events (30-minute window), exclude planned shutdowns, flag batch-closed dockets (`08:00`, `16:00`, `00:00`), and compute urban vs. rural restoration times (median, 90th percentile, and % within SLA standard). |
| **Dashboard** | Swetha R | — | Builds the fast, interactive Streamlit web dashboard featuring date, category, and subdivision filters, ranked subdivision performance tables, daily/backlog trends, and automated Weekly Docket Position and Monthly SoP report views. |
| **Report** | Folorunso Habeebullahi Taye | Swetha R | Compiles the executive findings report (up to 6 charts and 3 recommendations) directly answering whether rural consumers wait longer than the standard allows, in which subdivisions, and whether the urban–rural gap is widening. |



## Week 2 – Ingestion and Validation Work Plan (1–7 December 2026)

Week 2 focuses on validating the monthly ingestion process, preserving rejected records, ensuring repeat-load safety, and preparing the pipeline for all twelve monthly files.

### Task sequence and ownership

| Sequence | Owner | Responsibility | Expected outcome |
|---|---|---|---|
| 1 | Swetha | Load one monthly file end-to-end and produce a run log | Verified first-month ingestion |
| 2 | Adebola | Define validation rules and reason codes; implement the rejects process and document the technical design | Rejected records preserved with reasons and row-count reconciliation |
| 3 | Anubha | Perform repeat-load testing using the same monthly file | Repeated loading does not change the resulting data counts |
| 4 | Habeeb, working with the team | Load all twelve monthly files without duplicates | Complete monthly ingestion |

### Working approach

Tasks will be completed sequentially. Each task must be completed and reviewed before the next task begins.

The repository maintainer coordinates integration, reviews contributions, maintains documentation and ensures that the loader, validation process and warehouse remain consistent.

### Week 2 acceptance checks

- Every source row is accounted for as loaded, loaded with a stated correction, or set aside with a reason.
- Names and phone numbers do not appear outside the raw source files.
- Repeat loading the same month does not change the resulting data counts.
- Source files remain unchanged.
- Row counts reconcile at each ingestion stage.
- All twelve monthly files can subsequently be loaded without duplicates.

## Week 4 – Privacy Verification and Pipeline Rebuild

The one-command rebuild is run with:

    python pipeline.py

The pipeline stages the monthly loads, rebuilds the warehouse and eight Parquet exports, validates expected row counts and privacy schemas, performs an exact-value check for consumer names and contact numbers, runs the automated tests, and publishes validated outputs.

Latest verified rebuild: 36,518 source rows accounted for as 30,475 clean records and 6,043 rejects; all eight Parquet exports validated; 25 automated tests passed. The exact-value privacy check found no matching consumer names or contact numbers in the checked outputs. This check does not detect every possible partial, embedded, or transformed value.

Raw source files remained unchanged. See [Week 4 privacy and rebuild validation](docs/week4-privacy-rebuild.md) for the detailed checks and results.
