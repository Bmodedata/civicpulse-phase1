import duckdb
import pandas as pd
import pytest
from pathlib import Path

import pipeline


def test_value_privacy_passes_when_no_raw_values_leak(tmp_path, monkeypatch):
    """Privacy validation passes when outputs contain no raw PII values."""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()

    for filename in pipeline.MONTH_FILES:
        pd.DataFrame({
            "CONSUMER_NAME": ["Synthetic Consumer One"],
            "CONTACT": ["08012345678"],
        }).to_csv(raw_dir / filename, index=False)

    monkeypatch.setattr(pipeline, "RAW_DIR", raw_dir)
    monkeypatch.setattr(pipeline, "PARQUET_TABLES", ["clean_dockets"])

    db_path = tmp_path / "test.duckdb"
    con = duckdb.connect(str(db_path))
    con.execute("""
        CREATE TABLE clean_dockets (
            DOCKET_NO VARCHAR,
            NATURE VARCHAR
        )
    """)
    con.execute("""
        INSERT INTO clean_dockets VALUES ('D001', 'NO SUPPLY')
    """)
    con.close()

    warehouse_dir = tmp_path / "warehouse"
    warehouse_dir.mkdir()

    pd.DataFrame({
        "DOCKET_NO": ["D001"],
        "NATURE": ["NO SUPPLY"],
    }).to_parquet(warehouse_dir / "clean_dockets.parquet", index=False)

    csv_path = tmp_path / "run_log.csv"
    pd.DataFrame({
        "file_name": ["sample.csv"],
        "rows_loaded": [1],
    }).to_csv(csv_path, index=False)

    pipeline.validate_value_privacy(
        db_path,
        warehouse_dir,
        [csv_path],
    )


def test_value_privacy_detects_exact_consumer_name_leak(tmp_path, monkeypatch):
    """Privacy validation rejects an exact synthetic consumer-name match."""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()

    for filename in pipeline.MONTH_FILES:
        pd.DataFrame({
            "CONSUMER_NAME": ["Synthetic Consumer One"],
            "CONTACT": ["08012345678"],
        }).to_csv(raw_dir / filename, index=False)

    monkeypatch.setattr(pipeline, "RAW_DIR", raw_dir)
    monkeypatch.setattr(pipeline, "PARQUET_TABLES", ["clean_dockets"])

    db_path = tmp_path / "test.duckdb"
    con = duckdb.connect(str(db_path))
    con.execute("""
        CREATE TABLE clean_dockets (
            DOCKET_NO VARCHAR,
            consumer_label VARCHAR
        )
    """)
    con.execute("""
        INSERT INTO clean_dockets
        VALUES ('D001', 'Synthetic Consumer One')
    """)
    con.close()

    warehouse_dir = tmp_path / "warehouse"
    warehouse_dir.mkdir()

    pd.DataFrame({
        "DOCKET_NO": ["D001"],
        "NATURE": ["NO SUPPLY"],
    }).to_parquet(warehouse_dir / "clean_dockets.parquet", index=False)

    csv_path = tmp_path / "run_log.csv"
    pd.DataFrame({
        "file_name": ["sample.csv"],
    }).to_csv(csv_path, index=False)

    with pytest.raises(RuntimeError, match="privacy validation failed"):
        pipeline.validate_value_privacy(
            db_path,
            warehouse_dir,
            [csv_path],
        )

def test_publish_outputs_restores_existing_files_after_failure(
    tmp_path, monkeypatch
):
    """A failed publication restores previously published files."""
    stage = tmp_path / "stage"
    stage.mkdir()

    stage_warehouse = stage / "warehouse"
    stage_warehouse.mkdir()

    project_root = tmp_path / "project"
    project_root.mkdir()

    warehouse_dir = project_root / "warehouse"
    warehouse_dir.mkdir()

    db_path = project_root / "civicpulse_12month.duckdb"
    run_log_path = project_root / "run_log.csv"
    rejects_path = project_root / "rejects_summary.csv"

    monkeypatch.setattr(pipeline, "DB_PATH", db_path)
    monkeypatch.setattr(pipeline, "ROOT", project_root)
    monkeypatch.setattr(pipeline, "WAREHOUSE_DIR", warehouse_dir)
    monkeypatch.setattr(pipeline, "PARQUET_TABLES", ["clean_dockets"])

    destinations = [
        (stage / "civicpulse_12month.duckdb", db_path),
        (stage / "run_log.csv", run_log_path),
        (stage / "rejects_summary.csv", rejects_path),
        (
            stage_warehouse / "clean_dockets.parquet",
            warehouse_dir / "clean_dockets.parquet",
        ),
    ]

    for source, destination in destinations:
        source.write_text("new content", encoding="utf-8")
        destination.write_text("original content", encoding="utf-8")

    original_copy2 = pipeline.shutil.copy2

    def fail_on_run_log_copy(source, destination):
        if (
            Path(source) == stage / "run_log.csv"
            and Path(destination) == run_log_path
        ):
            raise OSError("Simulated publication failure")

        return original_copy2(source, destination)

    monkeypatch.setattr(pipeline.shutil, "copy2", fail_on_run_log_copy)

    with pytest.raises(OSError, match="Simulated publication failure"):
        pipeline.publish_outputs(stage, stage_warehouse)

    assert db_path.read_text(encoding="utf-8") == "original content"
    assert run_log_path.read_text(encoding="utf-8") == "original content"
    assert rejects_path.read_text(encoding="utf-8") == "original content"
    assert (
        warehouse_dir / "clean_dockets.parquet"
    ).read_text(encoding="utf-8") == "original content"
