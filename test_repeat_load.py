import csv
import duckdb
from load_month import process_file, verify_repeat_load


def test_repeat_load_idempotency(tmp_path):
    csv_file = tmp_path / "repeat_load_test.csv"
    db_path = tmp_path / "repeat_load_test.duckdb"

    columns = [
        "DOCKET_NO", "LOGGED_AT", "CLOSED_AT", "NATURE",
        "SUBDIVISION", "STATUS", "MODE", "FEEDER", "CONS_CAT"
    ]

    rows = [
        {
            "DOCKET_NO": "TEST001",
            "LOGGED_AT": "2025-11-01 09:00:00",
            "CLOSED_AT": "",
            "NATURE": "TEST",
            "SUBDIVISION": "KATOL",
            "STATUS": "OPEN",
            "MODE": "App",
            "FEEDER": "F-KAT-01",
            "CONS_CAT": "DOMESTIC",
        },
        {
            "DOCKET_NO": "TEST001",
            "LOGGED_AT": "2025-11-01 10:00:00",
            "CLOSED_AT": "",
            "NATURE": "NO SUPPLY",
            "SUBDIVISION": "KATOL",
            "STATUS": "OPEN",
            "MODE": "Phone",
            "FEEDER": "F-KAT-01",
            "CONS_CAT": "DOMESTIC",
        },
    ]

    with csv_file.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    con = duckdb.connect(str(db_path))

    try:
        process_file(str(csv_file), con, record_run=False)

        clean_count = con.execute(
            "SELECT COUNT(*) FROM clean_dockets"
        ).fetchone()[0]

        reject_count = con.execute(
            "SELECT COUNT(*) FROM rejects"
        ).fetchone()[0]

        assert clean_count == 1
        assert reject_count == 1

        reason = con.execute(
            "SELECT reason_code FROM rejects"
        ).fetchone()[0]

        assert reason == "EXCL_TEST_ROW"

        verify_repeat_load(str(csv_file), con)

        assert con.execute(
            "SELECT COUNT(*) FROM clean_dockets"
        ).fetchone()[0] == clean_count

        assert con.execute(
            "SELECT COUNT(*) FROM rejects"
        ).fetchone()[0] == reject_count

        tables = [
            row[0] for row in con.execute("SHOW TABLES").fetchall()
        ]
        assert "run_log" not in tables

    finally:
        con.close()
def test_shift_change_flag_applies_only_to_no_supply(tmp_path):
    csv_file = tmp_path / "shift_change_test.csv"
    db_path = tmp_path / "shift_change_test.duckdb"

    columns = [
        "DOCKET_NO", "LOGGED_AT", "CLOSED_AT", "NATURE",
        "SUBDIVISION", "STATUS", "MODE", "FEEDER", "CONS_CAT"
    ]

    rows = [
        {
            "DOCKET_NO": "SHIFT001",
            "LOGGED_AT": "2025-11-01 07:00:00",
            "CLOSED_AT": "2025-11-01 08:00:00",
            "NATURE": "NO SUPPLY",
            "SUBDIVISION": "KATOL",
            "STATUS": "CLOSED",
            "MODE": "App",
            "FEEDER": "F-KAT-01",
            "CONS_CAT": "DOMESTIC",
        },
        {
            "DOCKET_NO": "SHIFT002",
            "LOGGED_AT": "2025-11-01 07:00:00",
            "CLOSED_AT": "2025-11-01 08:00:00",
            "NATURE": "VOLTAGE",
            "SUBDIVISION": "KATOL",
            "STATUS": "CLOSED",
            "MODE": "App",
            "FEEDER": "F-KAT-01",
            "CONS_CAT": "DOMESTIC",
        },
    ]

    with csv_file.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    con = duckdb.connect(str(db_path))

    try:
        process_file(str(csv_file), con, record_run=False)

        results = con.execute("""
            SELECT DOCKET_NO, is_batch_closed
            FROM clean_dockets
            ORDER BY DOCKET_NO
        """).fetchall()

        assert results == [
            ("SHIFT001", True),
            ("SHIFT002", False),
        ]

    finally:
        con.close()