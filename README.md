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

## Team Role Split
| Module | Lead | Support / Collaborator |
| :--- | :--- | :--- |
| **Loader** | Adebola Bakare | — |
| **Checks** | Adebola Bakare | — |
| **Warehouse** | Anubha Chaturvedi *(TBC)* | Team |
| **Measures** | Swetha R | Folorunso Habeebullahi Taye |
| **Dashboard** | Swetha R | — |
| **Report** | Folorunso Habeebullahi Taye | Swetha R |
