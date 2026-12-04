"""Export private numeric replay inputs and exact Python reference selections."""

import argparse
import csv
from hashlib import sha256
import json
import math
from pathlib import Path

import pandas as pd

from .__main__ import model_study
from .cohort import build_cohort, load_inspections
from .policy import capacity_selection, rank_week
from .source import download, verify_snapshot

ROOT = Path(__file__).resolve().parents[1]


def export(work: Path, out: Path, release: Path) -> None:
    published = json.loads(release.read_text(encoding="utf-8"))
    raw = download(work / "raw")
    manifest = verify_snapshot(raw, raw.with_name("manifest.json"))
    if manifest["sha256"] != published["data_source"]["sha256"]:
        raise ValueError("Source hash differs from the published study. Cannot establish parity.")
    inspections, _ = load_inspections(raw)
    study, holdout, chosen = model_study(build_cohort(inspections, lag_days=published["main_lag_days"]))
    if chosen != published["selected_model"] or study["splits"]["test"] != published["splits"]["test"]:
        raise ValueError("Rebuilt holdout split or model choice differs from the published study.")
    frame = holdout.copy()
    frame["row_key"] = range(1, len(frame) + 1)
    keys = frame["license"] ^ (frame["week"].astype("int64") // (10**9))
    hashed = pd.util.hash_pandas_object(keys, index=False)
    if frame.assign(tie=hashed).duplicated(["week", "tie"]).any():
        raise ValueError("The holdout has an ambiguous tie-break.")
    frame["tie_order"] = hashed.groupby(frame["week"]).rank(method="first").astype(int)
    frame["visit_day"] = frame["date"].dt.dayofweek
    frame["coverage_group"] = frame.groupby("week")["prior_zip"].rank(method="dense").astype(int)
    scenarios = sorted(published["replay"], key=lambda s: (s["capacity"], s["method"], s["reserve"]))
    weeks = list(frame.groupby("week", sort=True))
    out.mkdir(parents=True, exist_ok=True)
    frame[["row_key", "week", "visit_day", "tie_order", "coverage_group", "days_since_visit", "structured", "combined", "y"]].to_csv(
        out / "scored_holdout.csv", index=False, date_format="%Y-%m-%d", lineterminator="\n"
    )

    with (out / "scenarios.csv").open("w", encoding="utf-8", newline="") as cases, (
        out / "expected.csv"
    ).open("w", encoding="utf-8", newline="") as matches:
        scenario_writer = csv.writer(cases, lineterminator="\n")
        match_writer = csv.writer(matches, lineterminator="\n")
        scenario_writer.writerow(("scenario_id", "capacity", "method", "reservation"))
        match_writer.writerow(("scenario_id", "week", "slots", "finds", "selection_sha256"))
        for scenario_id, scenario in enumerate(scenarios, start=1):
            capacity, method, reserve = (scenario[k] for k in ("capacity", "method", "reserve"))
            scenario_writer.writerow((scenario_id, capacity, method, reserve))
            totals = {"slots": 0, "finds": 0}
            for monday, week in weeks:
                slots = math.ceil(len(week) * capacity / 100)
                selected = capacity_selection(rank_week(week, method), slots, reserve)
                finds = int(week.loc[selected, "y"].sum())
                picks = ",".join(map(str, sorted(week.loc[selected, "row_key"])))
                match_writer.writerow((scenario_id, monday.date().isoformat(), slots, finds,
                                       sha256(picks.encode("utf-8")).hexdigest()))
                totals["slots"] += slots
                totals["finds"] += finds
            if totals != {key: scenario[key] for key in totals}:
                raise ValueError(f"Python replay differs from the release for scenario {scenario_id}.")
    print(f"Prepared {len(frame):,} locally scored rows, {len(scenarios)} scenarios, and {len(weeks)} weeks.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=ROOT / "data")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--release", type=Path, default=ROOT / "docs" / "study.json")
    options = parser.parse_args()
    export(options.work, options.out, options.release)


if __name__ == "__main__":
    main()
