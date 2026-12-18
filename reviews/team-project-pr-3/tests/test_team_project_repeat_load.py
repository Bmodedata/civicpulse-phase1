import csv
import sys
import tempfile
import unittest
from pathlib import Path

import duckdb

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))

from monthly_loader_core import load_monthly_complaints


class TestRepeatLoad(unittest.TestCase):

    def test_same_csv_loaded_twice_no_duplicates(self):
        with tempfile.TemporaryDirectory() as temp:
            csv_path = Path(temp) / "KJSL_complaints_2025_11.csv"
            db_path = Path(temp) / "test.duckdb"

            with open(csv_path, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["complaint_id", "complaint_type"])
                writer.writerow(["C001", "Water"])
                writer.writerow(["C002", "Sewer"])

            first_result = load_monthly_complaints(
                str(csv_path), str(db_path)
            )
            second_result = load_monthly_complaints(
                str(csv_path), str(db_path)
            )

            con = duckdb.connect(str(db_path), read_only=True)
            try:
                count = con.execute(
                    "SELECT COUNT(*) FROM complaints"
                ).fetchone()[0]

                run_count = con.execute(
                    "SELECT COUNT(*) FROM run_log"
                ).fetchone()[0]
            finally:
                con.close()

            self.assertEqual(first_result["rows_loaded"], 2)
            self.assertEqual(second_result["rows_loaded"], 0)
            self.assertEqual(second_result["status"], "SKIPPED")
            self.assertEqual(count, 2)
            self.assertEqual(run_count, 2)


    def test_different_csv_loads_new_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            first_csv = Path(temp) / "KJSL_complaints_2025_11.csv"
            second_csv = Path(temp) / "KJSL_complaints_2025_12.csv"
            db_path = Path(temp) / "test.duckdb"

            for csv_path, rows in [
                (first_csv, [["C001", "Water"], ["C002", "Sewer"]]),
                (second_csv, [["C003", "Road"]]),
            ]:
                with open(csv_path, "w", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(["complaint_id", "complaint_type"])
                    writer.writerows(rows)

            first_result = load_monthly_complaints(
                str(first_csv), str(db_path)
            )
            second_result = load_monthly_complaints(
                str(second_csv), str(db_path)
            )

            con = duckdb.connect(str(db_path), read_only=True)
            try:
                count = con.execute(
                    "SELECT COUNT(*) FROM complaints"
                ).fetchone()[0]
            finally:
                con.close()

            self.assertEqual(first_result["rows_loaded"], 2)
            self.assertEqual(second_result["rows_loaded"], 1)
            self.assertEqual(second_result["status"], "SUCCESS")
            self.assertEqual(count, 3)



if __name__ == "__main__":
    unittest.main()
