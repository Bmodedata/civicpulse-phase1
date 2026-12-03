import os
import sys
import time
from datetime import datetime
from pathlib import Path
import pandas as pd
import duckdb

# Portable paths with environment-variable overrides
CODE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CODE_DIR.parent
RAW_DIR = Path(os.getenv("CIVICPULSE_RAW_DIR", PROJECT_ROOT))
DB_PATH = Path(os.getenv("CIVICPULSE_DB_PATH", PROJECT_ROOT / "civicpulse.duckdb"))
LOG_PATH = CODE_DIR / "run_log.csv"
REJECTS_SUMMARY_PATH = CODE_DIR / "rejects_summary.csv"

ASSIGNED_FILES = [
    "VUVL_dockets_2025_11.csv",
    "VUVL_dockets_2025_12.csv",
    "VUVL_dockets_2026_01.csv",
]

ALL_TWELVE_FILES = [
    "VUVL_dockets_2025_11.csv",
    "VUVL_dockets_2025_12.csv",
    "VUVL_dockets_2026_01.csv",
    "VUVL_dockets_2026_02.csv",
    "VUVL_dockets_2026_03.csv",
    "VUVL_dockets_2026_04.csv",
    "VUVL_dockets_2026_05.csv",
    "VUVL_dockets_2026_06.csv",
    "VUVL_dockets_2026_07.csv",
    "VUVL_dockets_2026_08.csv",
    "VUVL_dockets_2026_09.csv",
    "VUVL_dockets_2026_10.csv",
]

VALID_SUBDIVISIONS = {
    "DHARAMPETH", "SITABULDI", "SAONER", "GANDHIBAGH", "NANDANVAN",
    "SADAR", "MAHAL", "MANEWADA", "TRIMURTI NAGAR", "UMRED",
    "HINGNA", "BUTIBORI", "KATOL", "KAMPTEE", "UNALLOCATED"
}


def standardize_nature(val: str) -> str:
    u = val.upper().strip()
    if "NO SUPPLY" in u or "SUPPLY FAILURE" in u:
        return "No Supply"
    if "VOLTAGE" in u:
        return "Voltage"
    if "METER" in u:
        return "Meter"
    if "TRANSFORMER" in u:
        return "Transformer"
    if "LINE SNAPPED" in u:
        return "Line Snapped"
    if "STREET LIGHT" in u:
        return "Street Light"
    return val.strip()


def standardize_subdivision(val: str) -> str:
    u = val.upper().strip()
    if u == "":
        return "Unallocated"
    if "DHARAMPETH" in u:
        return "Dharampeth"
    if "HINGNA" in u:
        return "Hingna"
    if "KAMPT" in u:
        return "Kamptee"
    return u.title()


def parse_mixed_timestamp(series: pd.Series) -> pd.Series:
    formats = [
        "%d-%m-%Y %H:%M",
        "%d/%m/%y %I:%M %p",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
    ]
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    for fmt in formats:
        mask = parsed.isna() & series.notna() & (series.astype(str).str.strip() != "")
        if not mask.any():
            break
        parsed.loc[mask] = pd.to_datetime(series.loc[mask].str.strip(), format=fmt, errors="coerce")
    return parsed


def resolve_csv_path(csv_filename: str) -> Path:
    for candidate in [Path(csv_filename), RAW_DIR / csv_filename, PROJECT_ROOT / csv_filename, CODE_DIR / csv_filename]:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        f"Could not find {csv_filename}. Checked CIVICPULSE_RAW_DIR={RAW_DIR}, {PROJECT_ROOT}, and {CODE_DIR}"
    )


def choose_best_closure(ts_a, status_a: str, ts_b, status_b: str):
    """Deterministic closure rule: retain earliest valid closure timestamp and its matching status."""
    a_valid = pd.notna(ts_a)
    b_valid = pd.notna(ts_b)
    if a_valid and b_valid:
        return (ts_a, status_a) if ts_a <= ts_b else (ts_b, status_b)
    if a_valid:
        return ts_a, status_a
    if b_valid:
        return ts_b, status_b
    return pd.NaT, status_a or status_b


def merge_notes(*note_strings: str) -> str:
    tokens = []
    for s in note_strings:
        if s:
            for item in str(s).split(";"):
                item = item.strip()
                if item and item not in tokens:
                    tokens.append(item)
    return ";".join(tokens)


def process_file(
    csv_filename: str,
    con: duckdb.DuckDBPyConnection,
    record_run: bool = True
):
    start_time = time.time()
    csv_path = resolve_csv_path(csv_filename)
    source_name = csv_path.name

    df = pd.read_csv(csv_path, dtype=str)
    rows_read = len(df)

    # 1-based data-row index (excluding header row) and source filename
    df["source_row_num"] = range(1, rows_read + 1)
    df["source_file"] = source_name

    # 1. Strip PII immediately (BRD / Annexure A.3: no names or phone numbers outside raw files)
    df = df.drop(columns=["CONSUMER_NAME", "CONTACT"], errors="ignore")

    # 2. Trim whitespace without altering raw values
    for col in ["DOCKET_NO", "NATURE", "SUBDIVISION", "STATUS", "MODE", "FEEDER", "CONS_CAT"]:
        if col in df.columns:
            df[col] = df[col].fillna("").str.strip()

    # 3. Parse timestamps & apply August 2026 UTC -> IST (+05:30) shift
    df["logged_ts"] = parse_mixed_timestamp(df["LOGGED_AT"])
    df["closed_ts"] = parse_mixed_timestamp(df["CLOSED_AT"])
    if "2026_08" in source_name:
        df["logged_ts"] = df["logged_ts"] + pd.Timedelta(hours=5, minutes=30)
        df["closed_ts"] = df["closed_ts"] + pd.Timedelta(hours=5, minutes=30)

    # 4. Run validation checks (never drop or silently alter failing rows)
    reason = pd.Series("", index=df.index)

    reason = reason.mask((reason == "") & (df["DOCKET_NO"] == ""), "ERR_MISSING_DOCKET_NO")
    reason = reason.mask((reason == "") & (df["NATURE"].str.upper() == "TEST"), "EXCL_TEST_ROW")
    reason = reason.mask((reason == "") & df["NATURE"].str.upper().str.contains("BILL|NEW CONN", regex=True), "EXCL_OUT_OF_SCOPE")

    bad_logged = df["logged_ts"].isna()
    bad_closed = df["CLOSED_AT"].notna() & (df["CLOSED_AT"].str.strip() != "") & df["closed_ts"].isna()
    reason = reason.mask((reason == "") & (bad_logged | bad_closed), "ERR_UNPARSEABLE_TS")

    closed_before_open = df["closed_ts"].notna() & (df["closed_ts"] < df["logged_ts"])
    reason = reason.mask((reason == "") & closed_before_open, "ERR_CLOSED_BEFORE_OPEN")

    std_subdiv = df["SUBDIVISION"].apply(standardize_subdivision)
    bad_subdiv = ~std_subdiv.str.upper().isin(VALID_SUBDIVISIONS)
    reason = reason.mask((reason == "") & bad_subdiv, "ERR_UNKNOWN_SUBDIV")

    df["reason_code"] = reason

    # 5. Order-independent duplicate consolidation (within-file & cross-file)
    tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
    existing_map = {}
    if "clean_dockets" in tables:
        existing_rows = con.execute(
            "SELECT DOCKET_NO, logged_ts, closed_ts, STATUS, modes_reported, correction_note "
            "FROM clean_dockets WHERE source_file != ?",
            [source_name],
        ).fetchall()
        existing_map = {
            r[0]: {
                "logged_ts": pd.Timestamp(r[1]) if pd.notna(r[1]) else pd.NaT,
                "closed_ts": pd.Timestamp(r[2]) if pd.notna(r[2]) else pd.NaT,
                "status": r[3] or "",
                "modes": r[4] or "",
                "note": r[5] or "",
            }
            for r in existing_rows
        }

    # Sort by earliest logged_ts so the earliest logged record is retained first
    df = df.sort_values(by=["logged_ts", "source_row_num"], na_position="last")

    valid_mask = df["reason_code"] == ""
    in_file_modes = (
        df[valid_mask]
        .groupby("DOCKET_NO")["MODE"]
        .apply(lambda s: list(dict.fromkeys([m for m in s if m])))
        .to_dict()
    )

    in_file_best_closed = {}
    for dno, grp in df[valid_mask].groupby("DOCKET_NO"):
        best_ts, best_st = pd.NaT, ""
        for _, r in grp.iterrows():
            best_ts, best_st = choose_best_closure(best_ts, best_st, r["closed_ts"], r["STATUS"])
        if pd.notna(best_ts):
            in_file_best_closed[dno] = (best_ts, best_st)

    eligible_mask = valid_mask & (df["DOCKET_NO"] != "")
    is_in_file_dup = pd.Series(False, index=df.index)
    is_in_file_dup.loc[eligible_mask] = (
        df.loc[eligible_mask]
        .duplicated(subset=["DOCKET_NO"], keep="first")
    )
    df["reason_code"] = df["reason_code"].mask(
        is_in_file_dup, "WARN_DUPLICATE_DOCKET"
    )

    for idx, row in df[df["reason_code"] == ""].iterrows():
        dno = row["DOCKET_NO"]
        if dno in in_file_best_closed:
            df.at[idx, "closed_ts"], df.at[idx, "STATUS"] = in_file_best_closed[dno]

    # Resolve cross-file duplicates: preserve superseded clean records in duplicate_audit
    dockets_to_replace_in_db = []
    inherited_notes = {}
    cross_file_updates = []

    for idx, row in df[df["reason_code"] == ""].iterrows():
        dno = row["DOCKET_NO"]
        if dno in existing_map:
            ex = existing_map[dno]
            combined_modes = ";".join(
                dict.fromkeys([m for m in ex["modes"].split(";") if m] + in_file_modes.get(dno, []))
            )
            best_closed, best_status = choose_best_closure(
                ex["closed_ts"], ex["status"], row["closed_ts"], row["STATUS"]
            )

            if pd.notna(row["logged_ts"]) and (pd.isna(ex["logged_ts"]) or row["logged_ts"] < ex["logged_ts"]):
                # Incoming record was logged earlier: archive existing clean record in duplicate_audit
                dockets_to_replace_in_db.append(dno)
                in_file_modes[dno] = combined_modes.split(";")
                df.at[idx, "closed_ts"] = best_closed
                df.at[idx, "STATUS"] = best_status
                inherited_notes[dno] = merge_notes(ex["note"], "MERGED_DUPLICATE_MODES")
            else:
                # Existing DB record was logged earlier: set incoming aside in rejects and update clean_dockets
                df.at[idx, "reason_code"] = "WARN_DUPLICATE_DOCKET"
                updated_note = merge_notes(ex["note"], "MERGED_DUPLICATE_MODES")
                cross_file_updates.append(
                    (combined_modes, best_closed if pd.notna(best_closed) else None, best_status, updated_note, dno)
                )

    if dockets_to_replace_in_db:
        dockets_to_replace_in_db = list(dict.fromkeys(dockets_to_replace_in_db))

        # Create an audit table using the existing clean_dockets structure.
        if "duplicate_audit" not in tables:
            con.execute("""
                CREATE TABLE duplicate_audit AS
                SELECT *,
                       CAST(NULL AS VARCHAR) AS audit_reason,
                       CAST(NULL AS TIMESTAMP) AS audit_timestamp
                FROM clean_dockets
                WHERE FALSE
            """)
            tables.append("duplicate_audit")

        placeholders = ",".join(["?"] * len(dockets_to_replace_in_db))

        # Preserve the old record before removing it from clean_dockets.
        con.execute(
            f"""
            INSERT INTO duplicate_audit
            SELECT *,
                   'SUPERSEDED_BY_EARLIER_LOGGED_DUPLICATE',
                   CURRENT_TIMESTAMP
            FROM clean_dockets
            WHERE DOCKET_NO IN ({placeholders})
            """,
            dockets_to_replace_in_db,
        )

        # Now remove the superseded records.
        con.execute(
            f"DELETE FROM clean_dockets WHERE DOCKET_NO IN ({placeholders})",
            dockets_to_replace_in_db,
        )

    for combined_modes, best_closed, best_status, updated_note, dno in cross_file_updates:
        con.execute(
            "UPDATE clean_dockets SET modes_reported = ?, closed_ts = ?, STATUS = ?, correction_note = ? WHERE DOCKET_NO = ?",
            [combined_modes, best_closed, best_status, updated_note, dno],
        )

    # Restore original CSV row order
    df = df.sort_values(by="source_row_num").reset_index(drop=True)

    # 6. Split into rejects (untouched non-PII raw fields + source_row_num) vs. clean_dockets
    rejects_df = df[df["reason_code"] != ""].copy()
    clean_df = df[df["reason_code"] == ""].copy()

    # 7. Record stated corrections & consolidated modes on clean_dockets
    clean_df["modes_reported"] = clean_df["DOCKET_NO"].map(
        lambda d: ";".join(in_file_modes.get(d, []))
    ).replace("", pd.NA).fillna(clean_df["MODE"])
    clean_df["nature_clean"] = clean_df["NATURE"].apply(standardize_nature)
    clean_df["subdivision_clean"] = clean_df["SUBDIVISION"].apply(standardize_subdivision)

    corrections = []
    for _, row in clean_df.iterrows():
        notes = []
        if row["SUBDIVISION"] == "":
            notes.append("FIX_UNALLOCATED_SUBDIV")
        elif row["SUBDIVISION"] != row["subdivision_clean"]:
            notes.append("FIX_SUBDIV_SPELLING")
        if row["NATURE"] != row["nature_clean"]:
            notes.append("FIX_NATURE_SPELLING")
        if "2026_08" in source_name and (pd.notna(row["logged_ts"]) or pd.notna(row["closed_ts"])):
            notes.append("FIX_UTC_TO_IST")
        if ";" in str(row["modes_reported"]):
            notes.append("MERGED_DUPLICATE_MODES")
        corrections.append(merge_notes(inherited_notes.get(row["DOCKET_NO"], ""), ";".join(notes)))
    clean_df["correction_note"] = corrections

    clean_df["is_batch_closed"] = clean_df["closed_ts"].dt.strftime("%H:%M:%S").isin(["08:00:00", "16:00:00", "00:00:00"])

    # 8. Idempotent load: preserve prior months; only replace rows for this source_file
    if "clean_dockets" in tables:
        con.execute("DELETE FROM clean_dockets WHERE source_file = ?", [source_name])
        con.execute("INSERT INTO clean_dockets SELECT * FROM clean_df")
    else:
        con.execute("CREATE TABLE clean_dockets AS SELECT * FROM clean_df")

    if "rejects" in tables:
        con.execute("DELETE FROM rejects WHERE source_file = ?", [source_name])
        con.execute("INSERT INTO rejects SELECT * FROM rejects_df")
    else:
        con.execute("CREATE TABLE rejects AS SELECT * FROM rejects_df")

    elapsed = round(time.time() - start_time, 3)
    rows_loaded = len(clean_df)
    rows_corrected = int((clean_df["correction_note"] != "").sum())
    rows_set_aside = len(rejects_df)
    assert rows_read == rows_loaded + rows_set_aside

    if record_run:
        con.execute(
            "INSERT INTO run_log VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                datetime.now(),
                source_name,
                rows_read,
                rows_loaded,
                rows_corrected,
                rows_set_aside,
                elapsed,
            ],
        )
    print(f"[{source_name}] Read: {rows_read} | Loaded: {rows_loaded} (Corrected: {rows_corrected}) | Set Aside: {rows_set_aside}")


def verify_repeat_load(test_file: str, con: duckdb.DuckDBPyConnection):
    """Verify that reloading a file does not change stored table contents."""
    clean_before = con.execute("""
        SELECT * FROM clean_dockets
        ORDER BY source_file, source_row_num
    """).df()

    rejects_before = con.execute("""
        SELECT * FROM rejects
        ORDER BY source_file, source_row_num
    """).df()

    audit_exists = "duplicate_audit" in [
        row[0] for row in con.execute("SHOW TABLES").fetchall()
    ]

    if audit_exists:
        audit_before = con.execute("""
            SELECT * FROM duplicate_audit
            ORDER BY source_file, source_row_num, audit_timestamp
        """).df()

    # Reprocess without recording this test as a normal ingestion run.
    process_file(test_file, con, record_run=False)

    clean_after = con.execute("""
        SELECT * FROM clean_dockets
        ORDER BY source_file, source_row_num
    """).df()

    rejects_after = con.execute("""
        SELECT * FROM rejects
        ORDER BY source_file, source_row_num
    """).df()

    pd.testing.assert_frame_equal(clean_before, clean_after)
    pd.testing.assert_frame_equal(rejects_before, rejects_after)

    if audit_exists:
        audit_after = con.execute("""
            SELECT * FROM duplicate_audit
            ORDER BY source_file, source_row_num, audit_timestamp
        """).df()

        pd.testing.assert_frame_equal(audit_before, audit_after)

    print(f"[REPEAT-LOAD PASS] {test_file}: all stored contents remain unchanged.")


def main():
    args = sys.argv[1:]
    if "--all" in args:
        files_to_load = ALL_TWELVE_FILES
    elif args:
        files_to_load = args
    else:
        files_to_load = ASSIGNED_FILES

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))

    try:
        # Ensure run_log matches the 7-column schema cleanly
        existing_tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
        if "run_log" in existing_tables:
            cols = [r[1] for r in con.execute("PRAGMA table_info('run_log')").fetchall()]
            if len(cols) != 7:
                con.execute("DROP TABLE run_log")

        con.execute("""
            CREATE TABLE IF NOT EXISTS run_log (
                run_timestamp TIMESTAMP,
                file_name VARCHAR,
                rows_read INTEGER,
                rows_loaded INTEGER,
                rows_corrected INTEGER,
                rows_set_aside INTEGER,
                time_taken_sec DOUBLE
            )
        """)

        for fname in files_to_load:
            process_file(fname, con, record_run=True)

        verify_repeat_load(files_to_load[0], con)

        clean_total = con.execute("SELECT COUNT(*) FROM clean_dockets").fetchone()[0]
        rejects_total = con.execute("SELECT COUNT(*) FROM rejects").fetchone()[0]
        audit_total = (
            con.execute("SELECT COUNT(*) FROM duplicate_audit").fetchone()[0]
            if "duplicate_audit" in [r[0] for r in con.execute("SHOW TABLES").fetchall()]
            else 0
        )
        print(
            f"\n=== DATABASE TOTALS === clean_dockets: {clean_total} | rejects: {rejects_total} | "
            f"duplicate_audit: {audit_total} | accounted_rows: {clean_total + rejects_total + audit_total}"
        )

        con.execute(f"COPY run_log TO '{LOG_PATH}' (HEADER, DELIMITER ',')")
        con.execute(f"""
            COPY (
                SELECT source_file, reason_code, COUNT(*) AS row_count, MIN(DOCKET_NO) AS sample_docket
                FROM rejects
                GROUP BY source_file, reason_code
                ORDER BY source_file, row_count DESC
            ) TO '{REJECTS_SUMMARY_PATH}' (HEADER, DELIMITER ',')
        """)
    finally:
        con.close()


if __name__ == "__main__":
    main()