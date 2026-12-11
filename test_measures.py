import pandas as pd
import pytest

from measures import (
    calculate_volume,
    calculate_median_time_to_close,
    calculate_p90_time_to_close,
    calculate_open_backlog,
    calculate_share_closed_within_allowed_time,
)


@pytest.fixture
def sample_dockets():
    """Synthetic docket records with known closure durations."""
    return pd.DataFrame([
        {
            "DOCKET_NO": "D001",
            "STATUS": "CLOSED",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": "2025-11-01 14:00:00",
            "nature_clean": "No Supply",
            "subdivision_clean": "Urban Site",
        },
        {
            "DOCKET_NO": "D002",
            "STATUS": "CLOSED",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": "2025-11-01 11:00:00",
            "nature_clean": "No Supply",
            "subdivision_clean": "Rural Site",
        },
        {
            "DOCKET_NO": "D003",
            "STATUS": "CLOSED",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": "2025-11-01 12:00:00",
            "nature_clean": "Voltage",
            "subdivision_clean": "Urban Site",
        },
        {
            "DOCKET_NO": "D004",
            "STATUS": "CLOSED",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": "2025-11-01 13:00:00",
            "nature_clean": "Voltage",
            "subdivision_clean": "Urban Site",
        },
        {
            "DOCKET_NO": "D005",
            "STATUS": "OPEN",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": None,
            "nature_clean": "No Supply",
            "subdivision_clean": "Urban Site",
        },
    ])


def test_calculate_volume(sample_dockets):
    """Volume counts distinct docket numbers."""
    duplicated = pd.concat(
        [sample_dockets, sample_dockets.iloc[[0]]],
        ignore_index=True,
    )
    assert calculate_volume(duplicated) == 5


def test_calculate_median_time_to_close(sample_dockets):
    """Median excludes open records and uses closure duration in hours."""
    assert calculate_median_time_to_close(sample_dockets) == 3.5


def test_calculate_p90_time_to_close(sample_dockets):
    """P90 uses the 90th percentile of valid closure durations."""
    assert calculate_p90_time_to_close(sample_dockets) == pytest.approx(4.7)


def test_calculate_open_backlog(sample_dockets):
    """Current backlog includes open and in-progress records."""
    assert calculate_open_backlog(sample_dockets) == 1


def test_calculate_historical_open_backlog():
    """Historical backlog includes records not yet closed at the as-of time."""
    data = pd.DataFrame([
        {
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": "2025-11-03 10:00:00",
        },
        {
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": None,
        },
        {
            "logged_ts": "2025-11-04 09:00:00",
            "closed_ts": None,
        },
    ])
    assert calculate_open_backlog(data, as_of="2025-11-02 23:59:59") == 2


def test_calculate_share_closed_within_allowed_time(sample_dockets):
    """Compliance uses the category target and the supplied area mapping."""
    targets = pd.DataFrame([
        {"NATURE": "NO SUPPLY", "URBAN_HRS": 4, "RURAL_HRS": 24},
        {"NATURE": "VOLTAGE", "URBAN_HRS": 240, "RURAL_HRS": 240},
    ])
    area_mapping = {
        "Urban Site": "urban",
        "Rural Site": "rural",
    }

    result = calculate_share_closed_within_allowed_time(
        sample_dockets,
        targets,
        area_mapping,
    )

    assert result == pytest.approx(75.0)

def test_ag_dockets_use_rural_sla_regardless_of_subdivision(sample_dockets):
    """AG dockets must use the Rural SLA regardless of subdivision."""
    data = sample_dockets.copy()
    data["CONS_CAT"] = ["AG", "RESIDENTIAL", "RESIDENTIAL", "RESIDENTIAL", "AG"]

    targets = pd.DataFrame([
        {"NATURE": "NO SUPPLY", "URBAN_HRS": 4, "RURAL_HRS": 24},
        {"NATURE": "VOLTAGE", "URBAN_HRS": 240, "RURAL_HRS": 240},
    ])

    area_mapping = {
        "Urban Site": "urban",
        "Rural Site": "rural",
    }

    result = calculate_share_closed_within_allowed_time(
        data,
        targets,
        area_mapping,
    )

    assert result == pytest.approx(100.0)
def test_compliance_rejects_missing_area_mapping(sample_dockets):
    """Compliance must not guess an unknown subdivision classification."""
    targets = pd.DataFrame([
        {"NATURE": "NO SUPPLY", "URBAN_HRS": 4, "RURAL_HRS": 24},
        {"NATURE": "VOLTAGE", "URBAN_HRS": 240, "RURAL_HRS": 240},
    ])

    with pytest.raises(ValueError, match="Missing urban/rural mapping"):
        calculate_share_closed_within_allowed_time(
            sample_dockets,
            targets,
            {"Urban Site": "urban"},
        )


def test_calculate_volume_requires_docket_number():
    """Volume must not silently count rows when docket IDs are missing."""
    data = pd.DataFrame({"STATUS": ["OPEN", "CLOSED"]})

    with pytest.raises(ValueError, match="DOCKET_NO"):
        calculate_volume(data)

def test_closure_measures_exclude_invalid_durations():
    """Closure measures exclude invalid timestamps and negative durations."""
    data = pd.DataFrame([
        {
            "STATUS": "CLOSED",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": "2025-11-01 11:00:00",
        },
        {
            "STATUS": "CLOSED",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": "2025-11-01 08:00:00",
        },
        {
            "STATUS": "CLOSED",
            "logged_ts": "invalid",
            "closed_ts": "2025-11-01 12:00:00",
        },
        {
            "STATUS": "OPEN",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": None,
        },
    ])

    assert calculate_median_time_to_close(data) == 2.0
    assert calculate_p90_time_to_close(data) == 2.0

def test_batch_closed_records_are_included_in_closure_measures():
    """Batch-closed dockets remain valid closed records for duration measures."""
    data = pd.DataFrame([
        {
            "STATUS": "CLOSED",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": "2025-11-01 12:00:00",
            "is_batch_closed": True,
        },
        {
            "STATUS": "CLOSED",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": "2025-11-01 11:00:00",
            "is_batch_closed": False,
        },
    ])

    assert calculate_median_time_to_close(data) == 2.5

def test_historical_backlog_excludes_docket_closed_at_reporting_time():
    """A docket closed at the reporting timestamp is no longer open."""
    data = pd.DataFrame([
        {
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": "2025-11-02 12:00:00",
        },
    ])

    assert calculate_open_backlog(
        data,
        as_of="2025-11-02 12:00:00",
    ) == 0

def test_compliance_rejects_missing_sla_target(sample_dockets):
    """Compliance must reject a closed complaint without an SLA target."""
    targets = pd.DataFrame([
        {"NATURE": "NO SUPPLY", "URBAN_HRS": 4, "RURAL_HRS": 24},
    ])
    area_mapping = {
        "Urban Site": "urban",
        "Rural Site": "rural",
    }

    with pytest.raises(ValueError, match="Missing SLA targets"):
        calculate_share_closed_within_allowed_time(
            sample_dockets,
            targets,
            area_mapping,
        )

def test_compliance_rejects_duplicate_sla_categories(sample_dockets):
    """Each complaint category must have exactly one SLA target row."""
    targets = pd.DataFrame([
        {"NATURE": "NO SUPPLY", "URBAN_HRS": 4, "RURAL_HRS": 24},
        {"NATURE": "NO SUPPLY", "URBAN_HRS": 6, "RURAL_HRS": 30},
        {"NATURE": "VOLTAGE", "URBAN_HRS": 240, "RURAL_HRS": 240},
    ])
    area_mapping = {
        "Urban Site": "urban",
        "Rural Site": "rural",
    }

    with pytest.raises(ValueError, match="Duplicate SLA categories"):
        calculate_share_closed_within_allowed_time(
            sample_dockets,
            targets,
            area_mapping,
        )

def test_compliance_rejects_blank_subdivision(sample_dockets):
    """A closed docket without a subdivision cannot be assigned an SLA."""
    data = sample_dockets.copy()
    data.loc[0, "subdivision_clean"] = None

    targets = pd.DataFrame([
        {"NATURE": "NO SUPPLY", "URBAN_HRS": 4, "RURAL_HRS": 24},
        {"NATURE": "VOLTAGE", "URBAN_HRS": 240, "RURAL_HRS": 240},
    ])
    area_mapping = {
        "Urban Site": "urban",
        "Rural Site": "rural",
    }

    with pytest.raises(ValueError, match="Missing urban/rural mapping"):
        calculate_share_closed_within_allowed_time(
            data,
            targets,
            area_mapping,
        )

def test_compliance_rejects_blank_complaint_category(sample_dockets):
    """A closed docket without a complaint category cannot be assessed."""
    data = sample_dockets.copy()
    data.loc[0, "nature_clean"] = None

    targets = pd.DataFrame([
        {"NATURE": "NO SUPPLY", "URBAN_HRS": 4, "RURAL_HRS": 24},
        {"NATURE": "VOLTAGE", "URBAN_HRS": 240, "RURAL_HRS": 240},
    ])
    area_mapping = {
        "Urban Site": "urban",
        "Rural Site": "rural",
    }

    with pytest.raises(ValueError, match="Missing SLA targets"):
        calculate_share_closed_within_allowed_time(
            data,
            targets,
            area_mapping,
        )

def test_compliance_rejects_non_positive_sla_target(sample_dockets):
    """SLA targets must be positive numbers of hours."""
    targets = pd.DataFrame([
        {"NATURE": "NO SUPPLY", "URBAN_HRS": 0, "RURAL_HRS": 24},
        {"NATURE": "VOLTAGE", "URBAN_HRS": 240, "RURAL_HRS": 240},
    ])
    area_mapping = {
        "Urban Site": "urban",
        "Rural Site": "rural",
    }

    with pytest.raises(ValueError, match="SLA targets must be positive"):
        calculate_share_closed_within_allowed_time(
            sample_dockets,
            targets,
            area_mapping,
        )

def test_compliance_returns_none_when_no_closed_dockets():
    """Compliance is undefined when there are no eligible closed dockets."""
    data = pd.DataFrame([
        {
            "STATUS": "OPEN",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": None,
            "nature_clean": "No Supply",
            "subdivision_clean": "Urban Site",
        },
    ])
    targets = pd.DataFrame([
        {"NATURE": "NO SUPPLY", "URBAN_HRS": 4, "RURAL_HRS": 24},
    ])

    result = calculate_share_closed_within_allowed_time(
        data,
        targets,
        {"Urban Site": "urban"},
    )

    assert result is None

def test_calculate_volume_ignores_blank_docket_numbers():
    """Blank docket identifiers must not inflate complaint volume."""
    data = pd.DataFrame({
        "DOCKET_NO": ["VU001", "VU002", "VU001", None, "", "   "]
    })

    assert calculate_volume(data) == 2

def test_compliance_rejects_blank_sla_category():
    """Every SLA target row must have a complaint category."""
    data = pd.DataFrame([
        {
            "STATUS": "CLOSED",
            "logged_ts": "2025-11-01 09:00:00",
            "closed_ts": "2025-11-01 10:00:00",
            "nature_clean": "No Supply",
            "subdivision_clean": "Urban Site",
        },
    ])
    targets = pd.DataFrame([
        {"NATURE": "", "URBAN_HRS": 4, "RURAL_HRS": 24},
    ])

    with pytest.raises(ValueError, match="blank"):
        calculate_share_closed_within_allowed_time(
            data,
            targets,
            {"Urban Site": "urban"},
        )
