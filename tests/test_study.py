"""Point-in-time, allocation and public output invariants."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from inspection_priority.cohort import STRUCTURED, build_cohort, narrative
from inspection_priority.model import fit_model
from inspection_priority.policy import block_interval, capacity_selection
from inspection_priority.source import verify_snapshot


def test_narrative_omits_template_headings():
    message = "1. REPORT HEADER - Comments: Temp 115°F | 2. SECOND HEADER - Comments: Grease on filter"
    assert narrative(message) == "temp f grease on filter"
    assert narrative("3. HEADER WITHOUT COMMENTS") == ""


def test_features_cannot_see_target_comment_or_cutoff_day():
    sample = pd.DataFrame(
        [
            (1, 1, "2024-12-16", "complaint", "Fail", "Risk 2 (Medium)", "60607", "Comments: old spill", 1),
            (2, 1, "2024-12-23", "complaint", "Pass", "Risk 1 (High)", "60608", "Comments: exact cutoff", 0),
            (3, 1, "2025-01-07", "canvass", "Fail", "Risk 3 (Low)", "60609", "Comments: target", 1),
            (4, 1, "2025-01-09", "canvass", "Pass", "Risk 3 (Low)", "60609", "Comments: within week", 0),
            (5, 2, "2025-01-08", "canvass", "Pass", "Risk 3 (Low)", "60609", "Comments: no history", 0),
        ],
        columns=["inspection_id", "license", "date", "inspection_type", "results", "risk", "zip", "violations", "y"],
    )
    sample["date"] = pd.to_datetime(sample["date"])
    sample["week"] = sample["date"] - pd.to_timedelta(sample["date"].dt.weekday, unit="D")
    cohort = build_cohort(sample, lag_days=14).set_index("license")
    assert len(cohort) == 2
    assert cohort.loc[1, "text"] == "old spill"
    assert cohort.loc[1, "last_visit"] == pd.Timestamp("2024-12-16")
    assert cohort.loc[1, "prior_risk"] == 2
    assert cohort.loc[1, "prior_zip"] == "60607"
    assert cohort.loc[1, "y"] == 1
    assert cohort.loc[2, "text"] == ""
    assert cohort.loc[2, "history_count"] == 0
    assert cohort.loc[2, "prior_zip"] == "Unavailable / other"
    assert "prior_zip" not in STRUCTURED


def test_proportional_reservation_preserves_capacity_and_representation():
    ranked = pd.DataFrame({"prior_zip": ["A", "A", "A", "A", "B", "B", "C"]}, index=[11, 12, 13, 14, 15, 16, 17])
    assert capacity_selection(ranked, 4, reservation=0).tolist() == [11, 12, 13, 14]
    assert set(capacity_selection(ranked, 4, reservation=100)) == {11, 12, 15, 17}
    assert set(capacity_selection(ranked, 4, reservation=50)) == {11, 12, 13, 15}
    with pytest.raises(ValueError):
        capacity_selection(ranked, 8)


def test_paired_bootstrap_keeps_equal_slot_rate_invariant():
    slots = np.arange(10, 91, 10)
    gains = slots // 10
    assert block_interval(gains, slots) == [10.0, 10.0]
    assert block_interval(-gains, slots, block_size=8) == [-10.0, -10.0]


def test_fit_does_not_learn_calibration_only_words():
    frame = pd.DataFrame({field: np.tile([0.0, 1.0], 30) for field in STRUCTURED})
    frame["y"] = np.tile([0, 1], 30)
    frame["text"] = np.tile(["clean new", "grease old"], 30)
    calibration = frame.assign(text="secretword")
    model = fit_model(frame, calibration, include_text=True)
    vectorizer = model.estimator[0].named_transformers_["narrative"]
    assert "secretword" not in vectorizer.vocabulary_
    assert np.all(np.isfinite(model.predict(calibration)))


def test_public_release_reconciles_and_contains_only_aggregate_fields():
    data = json.loads(Path("docs/study.json").read_text(encoding="utf-8"))
    assert data["splits"]["test"]["last_monday"] < data["data_source"]["historical_end_exclusive"]
    assert data["splits"]["calibration"]["last_monday"] < data["splits"]["validation"]["first_monday"]
    assert data["splits"]["validation"]["last_monday"] < data["splits"]["test"]["first_monday"]
    assert len(data["replay"]) == 24
    total = data["splits"]["test"]["n"]
    for row in data["replay"]:
        assert row["finds"] <= row["slots"]
        assert 0 <= row["capture_rate"] <= 1
        assert row["yield_per_100"] == pytest.approx(100 * row["finds"] / row["slots"])
        assert row["delta_per_100"] == pytest.approx(100 * (row["finds"] - row["baseline_finds"]) / row["slots"])
        assert all(group["n"] >= 100 for group in row["groups"])
        assert sum(group["n"] for group in row["groups"]) + row["suppressed_group_rows"] == total
        assert all(set(group) == {"zip", "n", "fails", "selection_rate", "failure_capture"} for group in row["groups"])


def test_raw_snapshot_hash_rejects_changed_bytes(tmp_path):
    source = tmp_path / "raw.csv"
    source.write_bytes(b"new data")
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"sha256":"expected"}', encoding="utf-8")
    with pytest.raises(ValueError, match="does not match"):
        verify_snapshot(source, manifest)
