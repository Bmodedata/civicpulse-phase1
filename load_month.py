import os
import sys
import time
from datetime import datetime
from pathlib import Path
import pandas as pd
import duckdb

# Portable paths so any teammate can run against the shared civicpulse.duckdb
CODE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CODE_DIR.parent
RAW_DIR = Path(os.getenv("CIVICPULSE_RAW_DIR", PROJECT_ROOT))
DB_PATH = Path(os.getenv("CIVICPULSE_DB_PATH", PROJECT_ROOT / "civicpulse.duckdb"))
LOG_PATH = CODE_DIR / "run_log.csv"
REJECTS_SUMMARY_PATH = CODE_DIR / "rejects_summary.csv"

DEFAULT_FILES = [
    "VUVL_dockets_2025_11.csv",
    "VUVL_dockets_2025_12.csv",
    "VUVL_dockets_2026_01.csv",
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
    raise FileNotFoundError(f"Could not find {csv_filename} in {RAW_DIR}, {PROJECT_ROOT}, or {CODE_DIR}")


def process_file(csv_filename: str, con: duckdb.DuckDBPyConnection):
    start_time = time.time()
    csv_path = resolve_csv_path(csv_filename)
    source_name = csv_path.name

    df = pd.read_csv(csv_path, dtype=str)
    rows_read = len(df)

    # 1-based data-row index (excluding CSV header row) and source filename
    df["source_row_num"] = range(1, rows_read + 1)
    df["source_file"] = source_name

    # 1. Strip PII immediately (Annexure A.3)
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

    # 5. Order-independent duplicate consolidation (within-file and cross-file)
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

    # Sort by earliest logged_ts so the earliest complaint is retained first
    df = df.sort_values(by=["logged_ts", "source_row_num"], na_position="last")

    valid_mask = df["reason_code"] == ""
    in_file_modes = (
        df[valid_mask]
        .groupby("DOCKET_NO")["MODE"]
        .apply(lambda s: list(dict.fromkeys([m for m in s if m])))
        .to_dict()
    )
    in_file_best_closed = (
        df[valid_mask & df["closed_ts"].notna()]
        .groupby("DOCKET_NO")[["closed_ts", "STATUS"]]
        .first()
        .to_dict("index")
    )

    is_in_file_dup = valid_mask & (df["DOCKET_NO"] != "") & df.duplicated(subset=["DOCKET_NO"], keep="first")
    df["reason_code"] = df["reason_code"].mask(is_in_file_dup, "WARN_DUPLICATE_DOCKET")

    # Apply best available closed_ts to the retained within-file row if a duplicate carried closure info
    for idx, row in df[df["reason_code"] == ""].iterrows():
        dno = row["DOCKET_NO"]
        if pd.isna(row["closed_ts"]) and dno in in_file_best_closed:
            df.at[idx, "closed_ts"] = in_file_best_closed[dno]["closed_ts"]
            df.at[idx, "STATUS"] = in_file_best_closed[dno]["STATUS"]

    # Resolve cross-file duplicates regardless of file load order
    dockets_to_replace_in_db = []
    cross_file_updates = []

    for idx, row in df[df["reason_code"] == ""].iterrows():
        dno = row["DOCKET_NO"]
        if dno in existing_map:
            ex = existing_map[dno]
            combined_modes = ";".join(
                dict.fromkeys([m for m in ex["modes"].split(";") if m] + in_file_modes.get(dno, []))
            )
            best_closed = row["closed_ts"] if pd.notna(row["closed_ts"]) else ex["closed_ts"]
            best_status = row["STATUS"] if pd.notna(row["closed_ts"]) else ex["status"]

            if pd.notna(row["logged_ts"]) and (pd.isna(ex["logged_ts"]) or row["logged_ts"] < ex["logged_ts"]):
                dockets_to_replace_in_db.append(dno)
                in_file_modes[dno] = combined_modes.split(";")
                df.at[idx, "closed_ts"] = best_closed
                df.at[idx, "STATUS"] = best_status
            else:
                df.at[idx, "reason_code"] = "WARN_DUPLICATE_DOCKET"
                new_note = ";".join(dict.fromkeys([n for n in ex["note"].split(";") if n] + ["MERGED_DUPLICATE_MODES"]))
                cross_file_updates.append((combined_modes, best_closed if pd.notna(best_closed) else None, best_status, new_note, dno))

    if dockets_to_replace_in_db:
        placeholders = ",".join(["?"] * len(dockets_to_replace_in_db))
        con.execute(f"DELETE FROM clean_dockets WHERE DOCKET_NO IN ({placeholders})", dockets_to_replace_in_db)

    for combined_modes, best_closed, best_status, new_note, dno in cross_file_updates:
        con.execute(
            "UPDATE clean_dockets SET modes_reported = ?, closed_ts = ?, STATUS = ?, correction_note = ? WHERE DOCKET_NO = ?",
            [combined_modes, best_closed, best_status, new_note, dno],
        )

    # Restore original CSV row order
    df = df.sort_values(by="source_row_num").reset_index(drop=True)

    # 6. Split into rejects table (untouched non-PII raw fields + source_row_num) vs. clean_dockets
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
        corrections.append(";".join(notes))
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

    con.execute(
        "INSERT INTO run_log VALUES (?, ?, ?, ?, ?, ?, ?)",
        [datetime.now(), source_name, rows_read, rows_loaded, rows_corrected, rows_set_aside, elapsed],
    )
    print(f"[{source_name}] Read: {rows_read} | Loaded: {rows_loaded} (Corrected: {rows_corrected}) | Set Aside: {rows_set_aside}")


def verify_repeat_load(test_file: str, con: duckdb.DuckDBPyConnection):
    before_clean = con.execute("SELECT COUNT(*) FROM clean_dockets").fetchone()[0]
    before_rejects = con.execute("SELECT COUNT(*) FROM rejects").fetchone()[0]
    process_file(test_file, con)
    after_clean = con.execute("SELECT COUNT(*) FROM clean_dockets").fetchone()[0]
    after_rejects = con.execute("SELECT COUNT(*) FROM rejects").fetchone()[0]
    assert before_clean == after_clean and before_rejects == after_rejects, "Repeat-load count mismatch!"
    print(f"[REPEAT-LOAD PASS] {test_file}: clean_dockets ({before_clean} -> {after_clean}), rejects ({before_rejects} -> {after_rejects})")


def main():
    files_to_load = sys.argv[1:] if len(sys.argv) > 1 else DEFAULT_FILES
    con = duckdb.connect(str(DB_PATH))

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
        process_file(fname, con)

    verify_repeat_load(files_to_load[0], con)

    con.execute(f"COPY run_log TO '{LOG_PATH}' (HEADER, DELIMITER ',')")
    con.execute(f"""
        COPY (
            SELECT source_file, reason_code, COUNT(*) AS row_count, MIN(DOCKET_NO) AS sample_docket
            FROM rejects
            GROUP BY source_file, reason_code
            ORDER BY source_file, row_count DESC
        ) TO '{REJECTS_SUMMARY_PATH}' (HEADER, DELIMITER ',')
    """)


if __name__ == "__main__":
    main()