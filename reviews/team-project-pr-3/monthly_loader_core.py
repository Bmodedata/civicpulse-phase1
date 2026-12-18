import hashlib
import os
import re
from datetime import datetime, timezone

import duckdb
import pandas as pd


def load_monthly_complaints(
    csv_path: str = "KJSL_complaints_2025_11.csv",
    db_path: str = "complaints.duckdb",
    target_table: str = "complaints",
    run_log_table: str = "run_log",
) -> dict:
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    started_at = datetime.now(timezone.utc).isoformat()

    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    # Identify the exact contents of the source file.
    with open(csv_path, "rb") as source:
        source_hash = hashlib.sha256(source.read()).hexdigest()

    match = re.search(
        r"(\d{4})[-_](\d{2})",
        os.path.basename(csv_path),
    )
    month_key = (
        f"{match.group(1)}-{match.group(2)}"
        if match else "unknown"
    )

    df = pd.read_csv(csv_path)
    rows_read = len(df)

    # Set aside empty rows and rows missing a complaint/ID key.
    id_candidates = [
        c for c in df.columns
        if "id" in c.lower() or "complaint" in c.lower()
    ]

    if id_candidates:
        key_col = id_candidates[0]
        invalid_mask = (
            df.isna().all(axis=1)
            | df[key_col].isna()
            | (df[key_col].astype(str).str.strip() == "")
        )
    else:
        invalid_mask = df.isna().all(axis=1)

    set_aside_df = df[invalid_mask].copy()
    valid_df = df[~invalid_mask].copy()
    rows_set_aside = len(set_aside_df)

    con = duckdb.connect(db_path)

    try:
        con.execute("BEGIN TRANSACTION")

        con.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {run_log_table} (
                run_id VARCHAR,
                started_at VARCHAR,
                source_file VARCHAR,
                month_key VARCHAR,
                rows_read INTEGER,
                rows_loaded INTEGER,
                rows_set_aside INTEGER,
                status VARCHAR
            )
            """
        )

        # Track previously processed source files by content hash.
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS load_manifest (
                source_hash VARCHAR PRIMARY KEY,
                source_file VARCHAR,
                month_key VARCHAR,
                processed_at VARCHAR
            )
            """
        )

        already_loaded = con.execute(
            """
            SELECT 1
            FROM load_manifest
            WHERE source_hash = ?
            """,
            [source_hash],
        ).fetchone()

        if already_loaded:
            con.execute(
                f"""
                INSERT INTO {run_log_table}
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    run_id,
                    started_at,
                    csv_path,
                    month_key,
                    rows_read,
                    0,
                    0,
                    "SKIPPED",
                ],
            )

            con.execute("COMMIT")

            return {
                "run_id": run_id,
                "month_key": month_key,
                "rows_read": rows_read,
                "rows_loaded": 0,
                "rows_set_aside": 0,
                "status": "SKIPPED",
            }

        if not valid_df.empty:
            con.register("valid_df_view", valid_df)

            con.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {target_table} AS
                SELECT * FROM valid_df_view WHERE 1=0
                """
            )

            con.execute(
                f"""
                INSERT INTO {target_table}
                SELECT * FROM valid_df_view
                """
            )

        rows_loaded = len(valid_df)

        if rows_set_aside > 0:
            set_aside_table = f"{target_table}_set_aside"
            con.register("set_aside_view", set_aside_df)

            con.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {set_aside_table} AS
                SELECT * FROM set_aside_view WHERE 1=0
                """
            )

            con.execute(
                f"""
                INSERT INTO {set_aside_table}
                SELECT * FROM set_aside_view
                """
            )

        status = (
            "SUCCESS"
            if rows_loaded == rows_read - rows_set_aside
            else "PARTIAL"
        )

        # Record the source only after its data has been processed.
        con.execute(
            """
            INSERT INTO load_manifest
            VALUES (?, ?, ?, ?)
            """,
            [
                source_hash,
                csv_path,
                month_key,
                started_at,
            ],
        )

        con.execute(
            f"""
            INSERT INTO {run_log_table}
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                run_id,
                started_at,
                csv_path,
                month_key,
                rows_read,
                rows_loaded,
                rows_set_aside,
                status,
            ],
        )

        con.execute("COMMIT")

        return {
            "run_id": run_id,
            "month_key": month_key,
            "rows_read": rows_read,
            "rows_loaded": rows_loaded,
            "rows_set_aside": rows_set_aside,
            "status": status,
        }

    except Exception:
        con.execute("ROLLBACK")
        raise

    finally:
        con.close()


if __name__ == "__main__":
    result = load_monthly_complaints(
        csv_path="KJSL_complaints_2025_11.csv",
        db_path="complaints.duckdb",
    )
    print("Loader Summary:", result)
