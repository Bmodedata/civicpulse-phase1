import os
import time
from datetime import datetime
import pandas as pd
import duckdb

BASE_DIR = r"D:\LogicVeda\CIVICPULSE_CODE"
RAW_DIR = r"D:\LogicVeda"
DB_PATH = os.path.join(BASE_DIR, "civicpulse.duckdb")
LOG_PATH = os.path.join(BASE_DIR, "run_log.csv")
REJECTS_SUMMARY_PATH = os.path.join(BASE_DIR, "rejects_summary.csv")

# Your 3 assigned files (out of 12 split across 4 team members)
ASSIGNED_FILES = [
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

def process_file(csv_filename: str, con: duckdb.DuckDBPyConnection):
    start_time = time.time()
    csv_path = os.path.join(RAW_DIR, csv_filename)
    if not os.path.exists(csv_path):
        csv_path = os.path.join(BASE_DIR, csv_filename)

    df = pd.read_csv(csv_path, dtype=str)
    rows_read = len(df)

    # Record original 1-based CSV row number and source filename
    df["source_row_num"] = range(1, rows_read + 1)
    df["source_file"] = csv_filename

    # 1. Strip PII immediately (Annexure A.3)
    df = df.drop(columns=["CONSUMER_NAME", "CONTACT"], errors="ignore")

    # 2. Trim whitespace without altering raw values
    for col in ["DOCKET_NO", "NATURE", "SUBDIVISION", "STATUS", "MODE", "FEEDER", "CONS_CAT"]:
        if col in df.columns:
            df[col] = df[col].fillna("").str.strip()

    # 3. Parse timestamps & adjust August 2026 UTC -> IST (+5:30)
    df["logged_ts"] = parse_mixed_timestamp(df["LOGGED_AT"])
    df["closed_ts"] = parse_mixed_timestamp(df["CLOSED_AT"])
    if "2026_08" in csv_filename:
        df["logged_ts"] = df["logged_ts"] + pd.Timedelta(hours=5, minutes=30)
        df["closed_ts"] = df["closed_ts"] + pd.Timedelta(hours=5, minutes=30)

    # 4. Run validation checks (never drop or silently fix failing rows)
    reason = pd.Series("", index=df.index)

    # Check missing DOCKET_NO before duplicate check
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

    # Sort by earliest logged_ts so duplicate dockets keep the first complaint logged
    df["reason_code"] = reason
    df = df.sort_values(by=["logged_ts", "source_row_num"], na_position="last")
    is_dup = (df["reason_code"] == "") & (df["DOCKET_NO"] != "") & df.duplicated(subset=["DOCKET_NO"], keep="first")
    df["reason_code"] = df["reason_code"].mask(is_dup, "WARN_DUPLICATE_DOCKET")

    # Restore original CSV row order
    df = df.sort_values(by="source_row_num").reset_index(drop=True)

    # 5. Split into rejects table (untouched raw fields + source_row_num) vs. clean_dockets
    rejects_df = df[df["reason_code"] != ""].copy()
    clean_df = df[df["reason_code"] == ""].copy()

    # 6. Record stated corrections explicitly (Three Row Outcomes)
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
        if "2026_08" in csv_filename:
            notes.append("FIX_UTC_TO_IST")
        corrections.append(";".join(notes))
    clean_df["correction_note"] = corrections

    clean_df["is_batch_closed"] = clean_df["closed_ts"].dt.strftime("%H:%M:%S").isin(["08:00:00", "16:00:00", "00:00:00"])

    # 7. Load idempotently into shared civicpulse.duckdb
    tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
    if "clean_dockets" in tables:
        con.execute("DELETE FROM clean_dockets WHERE source_file = ?", [csv_filename])
        con.execute("INSERT INTO clean_dockets SELECT * FROM clean_df")
    else:
        con.execute("CREATE TABLE clean_dockets AS SELECT * FROM clean_df")

    if "rejects" in tables:
        con.execute("DELETE FROM rejects WHERE source_file = ?", [csv_filename])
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
        [datetime.now(), csv_filename, rows_read, rows_loaded, rows_corrected, rows_set_aside, elapsed],
    )
    print(f"[{csv_filename}] Read: {rows_read} | Loaded: {rows_loaded} (Corrected: {rows_corrected}) | Set Aside: {rows_set_aside}")

def main():
    con = duckdb.connect(DB_PATH)

    con.execute("DROP TABLE IF EXISTS clean_dockets")
    con.execute("DROP TABLE IF EXISTS rejects")
    con.execute("DROP TABLE IF EXISTS run_log")

    con.execute("""
        CREATE TABLE run_log (
            run_timestamp TIMESTAMP,
            file_name VARCHAR,
            rows_read INTEGER,
            rows_loaded INTEGER,
            rows_corrected INTEGER,
            rows_set_aside INTEGER,
            time_taken_sec DOUBLE
        )
    """)

    for fname in ASSIGNED_FILES:
        process_file(fname, con)

    con.execute(f"COPY run_log TO '{LOG_PATH}' (HEADER, DELIMITER ',')")
    con.execute(f"""
        COPY (
            SELECT source_file, reason_code, COUNT(*) AS row_count, MIN(DOCKET_NO) AS sample_docket
            FROM rejects
            GROUP BY source_file, reason_code
            ORDER BY source_file, row_count DESC
        ) TO '{REJECTS_SUMMARY_PATH}' (HEADER, DELIMITER ',')
    """)

    print("\n=== REJECTS SUMMARY ===")
    print(con.execute("""
        SELECT source_file, reason_code, COUNT(*) AS row_count, MIN(DOCKET_NO) AS sample_docket
        FROM rejects
        GROUP BY source_file, reason_code
        ORDER BY source_file, row_count DESC
    """).df())

if __name__ == "__main__":
    main()