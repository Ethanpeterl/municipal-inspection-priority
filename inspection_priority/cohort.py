"""Establish what was knowable when each inspection week began."""

import re
from pathlib import Path

import numpy as np
import pandas as pd

KNOWN_RESULTS = {"Pass", "Pass w/ Conditions", "Fail"}
TRAIN_FROM = pd.Timestamp("2020-01-06")
FIT_UNTIL = pd.Timestamp("2023-01-02")
CALIBRATE_UNTIL = pd.Timestamp("2024-01-01")
VALIDATE_UNTIL = pd.Timestamp("2025-01-06")
TEST_UNTIL = pd.Timestamp("2025-12-29")
STRUCTURED = (
    "history_count",
    "smoothed_fail_rate",
    "last_fail",
    "last_conditional",
    "days_since_visit",
    "prior_risk",
    "has_comment",
)
COMMENT_MARKER = re.compile(r"(?i)comments:\s*")
NON_LETTERS = re.compile(r"[^A-Za-z ]+")


def narrative(violations: str) -> str:
    """Use inspector narrative only, excluding violation headings and numbers."""
    comments = [COMMENT_MARKER.split(segment, maxsplit=1)[1] for segment in violations.split("|") if COMMENT_MARKER.search(segment)]
    words = NON_LETTERS.sub(" ", " ".join(comments)).casefold().split()
    return " ".join(words[:500])


def load_inspections(path: Path) -> tuple[pd.DataFrame, dict]:
    raw = pd.read_csv(path, dtype={"license_": "Int64", "zip": "string"}, keep_default_na=False, na_values={"license_": [""]})
    required = {
        "inspection_id", "license_", "inspection_date", "inspection_type",
        "results", "risk", "zip", "violations",
    }
    if set(raw.columns) != required or raw["inspection_id"].duplicated().any():
        raise ValueError("Source schema or unique inspection ID check failed")
    raw = raw.rename(columns={"license_": "license", "inspection_date": "date"})
    raw["date"] = pd.to_datetime(raw["date"], errors="raise").dt.normalize()
    if not raw["date"].between(pd.Timestamp("2018-07-01"), TEST_UNTIL, inclusive="left").all():
        raise ValueError("An inspection fell outside the snapshot window")
    valid = raw.loc[(raw["license"] > 0).fillna(False) & raw["results"].isin(KNOWN_RESULTS)].copy()
    valid["inspection_type"] = valid["inspection_type"].str.strip().str.casefold()
    valid["license"] = valid["license"].astype("int64")
    fields = [column for column in valid.columns if column != "inspection_id"]
    deduped = valid.sort_values("inspection_id").drop_duplicates(fields)
    unique_days = deduped.loc[~deduped.duplicated(["license", "date"], keep=False)].copy()
    unique_days["y"] = unique_days["results"].eq("Fail").astype(int)
    unique_days["week"] = unique_days["date"] - pd.to_timedelta(unique_days["date"].dt.weekday, unit="D")
    return unique_days, {
        "raw_rows": len(raw),
        "missing_license_rows": int((~(raw["license"] > 0).fillna(False)).sum()),
        "non_outcome_rows": int((~raw["results"].isin(KNOWN_RESULTS)).sum()),
        "rejected_missing_license_or_result": len(raw) - len(valid),
        "duplicate_selected_field_rows": len(valid) - len(deduped),
        "ambiguous_same_license_day_rows": len(deduped) - len(unique_days),
        "eligible_history_rows": len(unique_days),
    }


def build_cohort(inspections: pd.DataFrame, lag_days: int = 14) -> pd.DataFrame:
    """Project features backward from Monday using strictly earlier records."""
    if lag_days < 0:
        raise ValueError("Lag must be nonnegative")
    observed = (
        inspections.loc[inspections["inspection_type"].eq("canvass")]
        .sort_values(["date", "inspection_id"])
        .drop_duplicates(["license", "week"])
    )
    candidates = observed.loc[observed["week"].ge(TRAIN_FROM), ["license", "date", "week", "y"]].copy()
    candidates["cutoff"] = candidates["week"] - pd.to_timedelta(lag_days, unit="D")
    # Use only historical columns on the right. The evaluated row contributes its date and label solely to replay.
    history = inspections[["license", "date", "y", "results", "risk", "zip", "violations"]].sort_values("date").copy()
    by_license = history.groupby("license", sort=False)
    history["history_count"] = by_license.cumcount() + 1
    history["fail_count"] = by_license["y"].cumsum()
    history["last_conditional"] = history["results"].eq("Pass w/ Conditions").astype(int)
    history["prior_risk"] = pd.to_numeric(history["risk"].str.extract(r"Risk ([1-3])")[0], errors="coerce")
    history["prior_zip"] = history["zip"].where(history["zip"].str.fullmatch(r"606\d{2}"), "Unavailable / other")
    history["text"] = history["violations"].map(narrative)
    history = history.rename(columns={"date": "last_visit", "y": "last_fail"})
    cohort = pd.merge_asof(
        candidates.sort_values("cutoff"),
        history.drop(columns=["results", "risk", "zip", "violations"]),
        left_on="cutoff",
        right_on="last_visit",
        by="license",
        allow_exact_matches=False,
        direction="backward",
    )
    has_history = cohort["last_visit"].notna()
    if (cohort.loc[has_history, "last_visit"] >= cohort.loc[has_history, "cutoff"]).any():
        raise AssertionError("Future or cutoff-day history reached a candidate")
    cohort["history_count"] = cohort["history_count"].fillna(0).astype(int)
    cohort["smoothed_fail_rate"] = (cohort.pop("fail_count").fillna(0) + 1) / (cohort["history_count"] + 4)
    cohort["days_since_visit"] = (cohort["week"] - cohort["last_visit"]).dt.days
    cohort["last_fail"] = cohort["last_fail"].fillna(0).astype(int)
    cohort["last_conditional"] = cohort["last_conditional"].fillna(0).astype(int)
    cohort["prior_zip"] = cohort["prior_zip"].fillna("Unavailable / other")
    cohort["text"] = cohort["text"].fillna("")
    cohort["has_comment"] = cohort["text"].ne("").astype(int)
    cohort["period"] = np.select(
        [
            cohort["week"].lt(FIT_UNTIL),
            cohort["week"].lt(CALIBRATE_UNTIL),
            cohort["week"].lt(VALIDATE_UNTIL),
            cohort["week"].lt(TEST_UNTIL),
        ],
        ["fit", "calibration", "validation", "test"],
        default="excluded",
    )
    return cohort.sort_values(["week", "license"]).reset_index(drop=True)
