from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile

import duckdb
import pandas as pd

from build_warehouse import build_warehouse, PARQUET_TABLES


ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"
TARGETS_PATH = RAW_DIR / "VUVL_dockets_targets.csv"
STAGING_ROOT = ROOT / ".pipeline_staging"
DB_PATH = ROOT / "civicpulse_12month.duckdb"
WAREHOUSE_DIR = ROOT / "data" / "warehouse"

MONTH_FILES = [
    f"VUVL_dockets_{year}_{month:02d}.csv"
    for year, month in [
        (2025, 11), (2025, 12),
        (2026, 1), (2026, 2), (2026, 3), (2026, 4),
        (2026, 5), (2026, 6), (2026, 7), (2026, 8),
        (2026, 9), (2026, 10),
    ]
]

EXPECTED_COUNTS = {
    "clean_dockets": 30475,
    "rejects": 6043,
    "run_log": 12,
    "dim_calendar": 365,
    "dim_categories": 6,
    "dim_subdivisions": 15,
    "fact_complaints": 30475,
    "fact_daily_backlog": 365,
}

PII_COLUMN_NAMES = {
    "CONSUMER_NAME",
    "CONTACT",
    "PHONE",
    "MOBILE",
    "EMAIL",
    "ADDRESS",
}


def check_inputs():
    """Confirm that all required source files are present."""
    missing = [
        RAW_DIR / filename
        for filename in MONTH_FILES
        if not (RAW_DIR / filename).is_file()
    ]

    if not TARGETS_PATH.is_file():
        missing.append(TARGETS_PATH)

    if missing:
        raise FileNotFoundError(
            "Required source files are missing:\n"
            + "\n".join(str(path) for path in missing)
        )

    print(f"Input check passed: {len(MONTH_FILES)} monthly files and targets CSV.")


def validate_database(db_path):
    """Check rebuilt database tables, row counts and privacy-related schemas."""
    con = duckdb.connect(str(db_path), read_only=True)

    try:
        tables = {
            row[0] for row in con.execute("SHOW TABLES").fetchall()
        }

        for table_name, expected in EXPECTED_COUNTS.items():
            if table_name not in tables:
                raise RuntimeError(f"Missing database table: {table_name}")

            actual = con.execute(
                f'SELECT COUNT(*) FROM "{table_name}"'
            ).fetchone()[0]

            if actual != expected:
                raise RuntimeError(
                    f"Unexpected row count in {table_name}: "
                    f"expected {expected:,}, found {actual:,}"
                )

        for table_name in tables:
            columns = {
                row[1].upper()
                for row in con.execute(
                    f'PRAGMA table_info("{table_name}")'
                ).fetchall()
            }
            exposed = columns & PII_COLUMN_NAMES

            if exposed:
                raise RuntimeError(
                    f"Potential personal-data columns found in "
                    f"{table_name}: {sorted(exposed)}"
                )

        print("Database row-count and privacy-schema checks passed.")
    finally:
        con.close()


def validate_parquet(output_dir):
    """Check all eight Parquet exports and their privacy-related schemas."""
    con = duckdb.connect(":memory:")

    try:
        for table_name in PARQUET_TABLES:
            parquet_path = output_dir / f"{table_name}.parquet"

            if not parquet_path.is_file():
                raise FileNotFoundError(
                    f"Expected Parquet output not found: {parquet_path}"
                )

            escaped_path = str(parquet_path.resolve()).replace("\\", "/").replace("'", "''")
            source = f"read_parquet('{escaped_path}')"

            actual = con.execute(
                f"SELECT COUNT(*) FROM {source}"
            ).fetchone()[0]

            expected = EXPECTED_COUNTS[table_name]

            if actual != expected:
                raise RuntimeError(
                    f"Unexpected Parquet row count in {table_name}: "
                    f"expected {expected:,}, found {actual:,}"
                )

            columns = {
                row[0].upper()
                for row in con.execute(
                    f"DESCRIBE SELECT * FROM {source}"
                ).fetchall()
            }

            exposed = columns & PII_COLUMN_NAMES
            if exposed:
                raise RuntimeError(
                    f"Potential personal-data columns found in "
                    f"{table_name}.parquet: {sorted(exposed)}"
                )

        print("All eight Parquet exports passed row-count and schema checks.")
    finally:
        con.close()



def validate_value_privacy(db_path, warehouse_dir, csv_paths):
    """Check staged outputs for exact raw consumer-name/contact values."""
    name_values = set()
    contact_values = set()

    for filename in MONTH_FILES:
        source_path = RAW_DIR / filename
        frame = pd.read_csv(source_path, dtype=str, keep_default_na=False)

        for column in frame.columns:
            column_name = column.strip().upper()

            if column_name == "CONSUMER_NAME":
                name_values.update(
                    re.sub(r"\s+", " ", value).strip().casefold()
                    for value in frame[column]
                    if len(re.sub(r"\s+", " ", value).strip()) >= 5
                )

            elif column_name == "CONTACT":
                contact_values.update(
                    re.sub(r"\D", "", value)
                    for value in frame[column]
                    if len(re.sub(r"\D", "", value)) >= 7
                )

    skipped_columns = {
        "DOCKET_NO",
        "SAMPLE_DOCKET",
        "SOURCE_ROW_NUM",
        "ROWS_READ",
        "ROWS_LOADED",
        "ROWS_CORRECTED",
        "ROWS_SET_ASIDE",
        "TIME_TAKEN_SEC",
        "OPENED_COUNT",
        "CLOSED_COUNT",
        "ACTIVE_BACKLOG_COUNT",
    }

    flagged = []

    def scan_frame(label, frame):
        for column in frame.columns:
            if str(column).upper() in skipped_columns:
                continue

            name_matches = 0
            contact_matches = 0

            for raw_value in frame[column].dropna():
                value = str(raw_value)

                normalized_name = re.sub(
                    r"\s+", " ", value
                ).strip().casefold()

                if (
                    len(normalized_name) >= 5
                    and normalized_name in name_values
                ):
                    name_matches += 1

                normalized_contact = re.sub(r"\D", "", value)

                if (
                    len(normalized_contact) >= 7
                    and normalized_contact in contact_values
                ):
                    contact_matches += 1

            if name_matches or contact_matches:
                flagged.append(
                    (label, str(column), name_matches, contact_matches)
                )

    con = duckdb.connect(str(db_path), read_only=True)

    try:
        tables = [
            row[0]
            for row in con.execute("SHOW TABLES").fetchall()
        ]

        for table_name in tables:
            frame = con.execute(
                f'SELECT * FROM "{table_name}"'
            ).fetchdf()

            scan_frame(f"database::{table_name}", frame)
    finally:
        con.close()

    parquet_con = duckdb.connect(":memory:")

    try:
        for table_name in PARQUET_TABLES:
            parquet_path = (
                warehouse_dir / f"{table_name}.parquet"
            )
            escaped_path = (
                parquet_path.resolve()
                .as_posix()
                .replace("'", "''")
            )

            frame = parquet_con.execute(
                f"SELECT * FROM read_parquet('{escaped_path}')"
            ).fetchdf()

            scan_frame(f"parquet::{table_name}", frame)
    finally:
        parquet_con.close()

    for csv_path in csv_paths:
        frame = pd.read_csv(
            csv_path,
            dtype=str,
            keep_default_na=False,
        )
        scan_frame(f"csv::{csv_path.name}", frame)

    print(
        "Privacy reference values collected: "
        f"{len(name_values)} names and "
        f"{len(contact_values)} contact numbers."
    )

    if flagged:
        print("Potential exact-value privacy matches detected:")
        for label, column, names, contacts in flagged:
            print(
                f"  {label} | column={column} | "
                f"name_matches={names} | contact_matches={contacts}"
            )

        raise RuntimeError(
            "Value-level privacy validation failed. "
            "Outputs were not published."
        )

    print(
        "Value-level privacy check passed: "
        "no exact consumer-name or contact-value matches found."
    )


def publish_outputs(stage, stage_warehouse):
    """Publish validated files, restoring existing files if publishing fails."""
    destinations = [
        (stage / "civicpulse_12month.duckdb", DB_PATH),
        (stage / "run_log.csv", ROOT / "run_log.csv"),
        (stage / "rejects_summary.csv", ROOT / "rejects_summary.csv"),
    ]

    for table_name in PARQUET_TABLES:
        destinations.append((
            stage_warehouse / f"{table_name}.parquet",
            WAREHOUSE_DIR / f"{table_name}.parquet",
        ))

    WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)

    backup_dir = stage / "publish_backup"
    backup_dir.mkdir(parents=True, exist_ok=True)

    backups = {}
    published = []

    try:
        for index, (_, destination) in enumerate(destinations):
            if destination.exists():
                backup = backup_dir / f"{index}_{destination.name}"
                shutil.copy2(destination, backup)
                backups[destination] = backup

        for source, destination in destinations:
            published.append(destination)
            shutil.copy2(source, destination)

    except Exception:
        for destination in reversed(published):
            if destination in backups:
                shutil.copy2(backups[destination], destination)
            elif destination.exists():
                destination.unlink()

        raise

    print("Validated database, CSV summaries and Parquet files published.")


def main():
    """Run the complete CivicPulse rebuild and validation sequence."""
    print("=== CivicPulse Phase 1: Full pipeline rebuild ===")

    check_inputs()

    STAGING_ROOT.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        prefix="rebuild_",
        dir=STAGING_ROOT
    ) as temporary_directory:
        stage = Path(temporary_directory)
        stage_db = stage / "civicpulse_12month.duckdb"
        stage_log = stage / "run_log.csv"
        stage_rejects = stage / "rejects_summary.csv"
        stage_warehouse = stage / "warehouse"
        stage_warehouse.mkdir()

        environment = os.environ.copy()
        # Forward slashes keep Windows paths safe inside DuckDB SQL statements.
        environment["CIVICPULSE_RAW_DIR"] = RAW_DIR.as_posix()
        environment["CIVICPULSE_DB_PATH"] = stage_db.as_posix()
        environment["CIVICPULSE_LOG_PATH"] = stage_log.as_posix()
        environment["CIVICPULSE_REJECTS_SUMMARY_PATH"] = stage_rejects.as_posix()

        print("\n=== Step 1: Load all 12 source files ===")
        subprocess.run(
            [sys.executable, str(ROOT / "load_month.py"), "--all"],
            cwd=ROOT,
            env=environment,
            check=True,
        )

        if not stage_db.is_file():
            raise RuntimeError("Loader did not create the staging database.")

        print("\n=== Step 2: Build warehouse and Parquet exports ===")
        counts = build_warehouse(
            stage_db,
            TARGETS_PATH,
            stage_warehouse,
        )

        print("\n=== Step 3: Validate rebuilt database ===")
        validate_database(stage_db)

        print("\n=== Step 4: Validate Parquet exports ===")
        validate_parquet(stage_warehouse)

        if not stage_log.is_file() or not stage_rejects.is_file():
            raise RuntimeError("Loader did not create both CSV summary files.")

        print("\n=== Step 4b: Run value-level privacy check ===")
        validate_value_privacy(
            stage_db,
            stage_warehouse,
            [stage_log, stage_rejects],
        )

        print("\n=== Step 5: Run automated tests ===")
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            cwd=ROOT,
            check=True,
        )

        print("\n=== Step 6: Publish validated outputs ===")
        publish_outputs(stage, stage_warehouse)

        print("\n=== REBUILD COMPLETED SUCCESSFULLY ===")
        for name, count in counts.items():
            print(f"{name}: {count:,}")

        print("Raw source files were not modified.")


if __name__ == "__main__":
    main()
