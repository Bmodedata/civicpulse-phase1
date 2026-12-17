"""Rebuild CivicPulse warehouse tables and Parquet exports."""

from pathlib import Path
import duckdb


PARQUET_TABLES = (
    "clean_dockets",
    "dim_calendar",
    "dim_categories",
    "dim_subdivisions",
    "fact_complaints",
    "fact_daily_backlog",
    "rejects",
    "run_log",
)


def sql_literal(value: Path) -> str:
    """Return a safely quoted SQL string literal for a filesystem path."""
    return "'" + str(value.resolve()).replace("\\", "/").replace("'", "''") + "'"


def build_warehouse(
    db_path: Path | str,
    targets_path: Path | str,
    output_dir: Path | str,
) -> dict[str, int]:
    """Build warehouse tables and export the eight established Parquet files."""
    db_path = Path(db_path).resolve()
    targets_path = Path(targets_path).resolve()
    output_dir = Path(output_dir).resolve()

    if not db_path.is_file():
        raise FileNotFoundError(f"Warehouse database not found: {db_path}")
    if not targets_path.is_file():
        raise FileNotFoundError(f"Targets CSV not found: {targets_path}")

    output_dir.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(db_path))
    try:
        existing_tables = {
            row[0] for row in con.execute("SHOW TABLES").fetchall()
        }
        required_tables = {"clean_dockets", "rejects", "run_log"}
        missing = required_tables - existing_tables
        if missing:
            raise RuntimeError(
                f"Loader database is missing required tables: {sorted(missing)}"
            )

        targets_sql = sql_literal(targets_path)

        # Reproduce the established warehouse transformations.
        con.execute("""
            CREATE OR REPLACE TABLE fact_dockets AS
            SELECT *,
                   strftime(logged_ts, '%Y_%m') AS dataset_month
            FROM clean_dockets
        """)

        con.execute(f"""
            CREATE OR REPLACE TABLE dim_targets AS
            SELECT * FROM read_csv_auto({targets_sql})
        """)

        con.execute("""
            CREATE OR REPLACE TABLE fact_complaints AS
            SELECT
                DOCKET_NO AS docket_no,
                logged_ts AS logged_at,
                closed_ts AS closed_at,
                nature_clean AS nature,
                subdivision_clean AS subdivision,
                UPPER(TRIM(STATUS)) AS status,
                NULLIF(TRIM(MODE), '') AS mode,
                NULLIF(TRIM(FEEDER), '') AS feeder,
                NULLIF(TRIM(CONS_CAT), '') AS consumer_category,
                dataset_month,
                source_file,
                modes_reported,
                reason_code,
                correction_note,
                is_batch_closed
            FROM fact_dockets
        """)

        con.execute("""
            CREATE OR REPLACE TABLE dim_categories AS
            SELECT DISTINCT
                c.nature,
                t.URBAN_HRS AS urban_target_hrs,
                t.RURAL_HRS AS rural_target_hrs
            FROM (SELECT DISTINCT nature FROM fact_complaints) c
            LEFT JOIN dim_targets t
              ON UPPER(TRIM(c.nature)) = UPPER(TRIM(t.NATURE))
        """)

        con.execute("""
            CREATE OR REPLACE TABLE dim_subdivisions AS
            SELECT DISTINCT subdivision
            FROM fact_complaints
            WHERE subdivision IS NOT NULL AND subdivision != ''
        """)

        con.execute("""
            CREATE OR REPLACE TABLE dim_calendar AS
            SELECT
                datum AS date,
                YEAR(datum) AS year,
                MONTH(datum) AS month,
                DAY(datum) AS day,
                DAYNAME(datum) AS day_name,
                CASE
                    WHEN DAYOFWEEK(datum) IN (0, 6) THEN TRUE
                    ELSE FALSE
                END AS is_weekend
            FROM (
                SELECT CAST(range AS DATE) AS datum
                FROM range(
                    DATE '2025-11-01',
                    DATE '2026-11-01',
                    INTERVAL 1 DAY
                )
            )
        """)

        con.execute("""
            CREATE OR REPLACE TABLE fact_daily_backlog AS
            SELECT
                cal.date,
                COALESCE(o.opened_count, 0) AS opened_count,
                COALESCE(c.closed_count, 0) AS closed_count,
                COUNT(comp.docket_no) AS active_backlog_count
            FROM dim_calendar cal
            LEFT JOIN (
                SELECT
                    CAST(logged_at AS DATE) AS activity_date,
                    COUNT(DISTINCT docket_no) AS opened_count
                FROM fact_complaints
                GROUP BY CAST(logged_at AS DATE)
            ) o ON o.activity_date = cal.date
            LEFT JOIN (
                SELECT
                    CAST(closed_at AS DATE) AS activity_date,
                    COUNT(DISTINCT docket_no) AS closed_count
                FROM fact_complaints
                WHERE closed_at IS NOT NULL
                GROUP BY CAST(closed_at AS DATE)
            ) c ON c.activity_date = cal.date
            LEFT JOIN fact_complaints comp
              ON CAST(comp.logged_at AS DATE) <= cal.date
             AND (
                 comp.closed_at IS NULL
                 OR CAST(comp.closed_at AS DATE) > cal.date
             )
            GROUP BY cal.date, o.opened_count, c.closed_count
            ORDER BY cal.date
        """)

        row_counts = {}
        for table_name in PARQUET_TABLES:
            output_path = output_dir / f"{table_name}.parquet"
            output_sql = sql_literal(output_path)

            con.execute(
                f"COPY {table_name} TO {output_sql} (FORMAT PARQUET)"
            )

            table_count = con.execute(
                f"SELECT COUNT(*) FROM {table_name}"
            ).fetchone()[0]
            parquet_count = con.execute(
                f"SELECT COUNT(*) FROM read_parquet({output_sql})"
            ).fetchone()[0]

            if table_count != parquet_count:
                raise RuntimeError(
                    f"Parquet row-count mismatch for {table_name}: "
                    f"table={table_count}, parquet={parquet_count}"
                )

            row_counts[table_name] = table_count

        return row_counts
    finally:
        con.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Build CivicPulse warehouse tables and Parquet exports."
    )
    parser.add_argument("--db", required=True, help="Path to the loader DuckDB database")
    parser.add_argument("--targets", required=True, help="Path to the targets CSV")
    parser.add_argument("--output", required=True, help="Parquet output directory")
    args = parser.parse_args()

    counts = build_warehouse(args.db, args.targets, args.output)
    print("Warehouse build completed. Parquet row counts:")
    for name, count in counts.items():
        print(f"  {name}: {count:,}")
