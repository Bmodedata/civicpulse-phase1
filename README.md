# CivicPulse Phase 1

## Project
Data Foundation and Service Analytics.

## Environment
- Python 3.11+
- DuckDB over Parquet (planned)
- Polars / pandas (planned)
- Streamlit (planned)
- Docker

## Setup

Create and activate the virtual environment:

    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1

Install dependencies:

    pip install -r requirements.txt

## Run the pipeline

    python pipeline.py

The initial pipeline stub confirms that the project environment is ready.

## Team Role Split & Responsibilities

| Module | Lead | Support / Collaborator | What This Role Actually Does |
| :--- | :--- | :--- | :--- |
| **Loader** | Adebola Bakare | — | Ingests the 12 monthly CSV docket files and targets file into the pipeline safely (without creating duplicates), drops personal names/phone numbers (`CONSUMER_NAME`, `CONTACT`), adjusts August 2026 UTC timestamps to IST (+5:30), and generates a load run log. |
| **Checks** | Adebola Bakare | — | Validates every row for valid dates (`CLOSED_AT >= LOGGED_AT`), valid complaint categories, and known subdivisions; quarantines broken rows with explicit reason codes (`rows_read = rows_loaded + rows_set_aside`), maps blank subdivisions to `"Unallocated"`, and excludes `TEST`, billing, and new-connection rows. |
| **Warehouse** | Anubha Chaturvedi | Team | Organizes the cleaned Parquet data into structured DuckDB SQL tables (complaints, categories, subdivisions, calendar, and daily backlog snapshots) so all metrics come from a single source of truth. |
| **Measures** | Swetha R | Folorunso Habeebullahi Taye | Writes the core business logic to group feeder fault events (30-minute window), exclude planned shutdowns, flag batch-closed dockets (`08:00`, `16:00`, `00:00`), and compute urban vs. rural restoration times (median, 90th percentile, and % within SLA standard). |
| **Dashboard** | Swetha R | — | Builds the fast, interactive Streamlit web dashboard featuring date, category, and subdivision filters, ranked subdivision performance tables, daily/backlog trends, and automated Weekly Docket Position and Monthly SoP report views. |
| **Report** | Folorunso Habeebullahi Taye | Swetha R | Compiles the executive findings report (up to 6 charts and 3 recommendations) directly answering whether rural consumers wait longer than the standard allows, in which subdivisions, and whether the urban–rural gap is widening. |

