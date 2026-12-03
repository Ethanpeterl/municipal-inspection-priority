"""Reproduce the time-split analysis and aggregate-only browser data."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .cohort import build_cohort, load_inspections
from .model import calibration_coefficients, coefficients, diagnostics, fit_model, reliability
from .policy import CAPACITIES, RESERVATIONS, evaluate_policy
from .source import download, verify_snapshot


def model_study(cohort: pd.DataFrame) -> tuple[dict, pd.DataFrame, str]:
    splits = {name: part.copy() for name, part in cohort.groupby("period")}
    for name in ("fit", "calibration", "validation", "test"):
        if name not in splits or splits[name]["y"].nunique() != 2:
            raise ValueError(f"{name} requires both outcome classes")
    fit = splits["fit"]
    calibration = splits["calibration"]
    models = {
        "structured": fit_model(fit, calibration, include_text=False),
        "combined": fit_model(fit, calibration, include_text=True),
    }
    metrics = {}
    for name in ("validation", "test"):
        period = splits[name]
        y = period["y"].to_numpy()
        for model, estimator in models.items():
            period[model] = estimator.predict(period)
        metrics[name] = {
            "prevalence_baseline": diagnostics(y, np.full(len(y), calibration["y"].mean())),
            **{model: diagnostics(y, period[model].to_numpy()) for model in models},
        }
    validation = metrics["validation"]
    chosen = "combined" if (
        validation["combined"]["average_precision"] >= validation["structured"]["average_precision"]
        and validation["combined"]["brier"] <= validation["structured"]["brier"]
    ) else "structured"
    holdout = splits["test"]
    results = {
        "splits": {
            name: {
                "n": len(part),
                "weeks": int(part["week"].nunique()),
                "positives": int(part["y"].sum()),
                "first_monday": part["week"].min().date().isoformat(),
                "last_monday": part["week"].max().date().isoformat(),
            }
            for name, part in splits.items()
        },
        "selected_model": chosen,
        "metrics": metrics,
        "calibration": {name: calibration_coefficients(model) for name, model in models.items()},
        "reliability": {
            name: reliability(holdout["y"].to_numpy(), holdout[name].to_numpy())
            for name in models
        },
        "selected_structured_coefficients": coefficients(models[chosen]),
        "holdout_with_prior_history": int(holdout["history_count"].gt(0).sum()),
        "holdout_with_prior_narrative": int(holdout["has_comment"].sum()),
        "holdout_no_history_failure_rate": float(holdout.loc[holdout["history_count"].eq(0), "y"].mean()),
    }
    return results, holdout, chosen


def run(work: Path, output: Path, sensitivity: bool = True) -> None:
    raw = download(work / "raw")
    provenance = verify_snapshot(raw, raw.with_name("manifest.json"))
    inspections, counts = load_inspections(raw)
    main_lag = 14
    study, test, chosen = model_study(build_cohort(inspections, lag_days=main_lag))
    aggregate = []
    for capacity in CAPACITIES:
        for method in ("chronological", "recency", "structured", "combined"):
            aggregate.append(evaluate_policy(test, capacity, method))
        for share in RESERVATIONS[1:]:
            aggregate.append(evaluate_policy(test, capacity, chosen, reservation=share))
    sensitivity_rows = []
    if sensitivity:
        for lag in (0, 30):
            result, holdout, _ = model_study(build_cohort(inspections, lag_days=lag))
            policy = evaluate_policy(holdout, 25, chosen)
            sensitivity_rows.append({
                "lag_days": lag,
                "holdout_with_prior_history": result["holdout_with_prior_history"],
                "holdout_metrics": result["metrics"]["test"],
                "delta_per_100": policy["delta_per_100"],
                "delta_ci95_block4": policy["delta_ci95_block4"],
            })
    result = {
        "schema_version": 1,
        "data_source": provenance,
        "cohort_counts": counts,
        "main_lag_days": main_lag,
        **study,
        "replay": aggregate,
        "text_ablation_policy": evaluate_policy(test, 25, "combined", reference="structured"),
        "lag_sensitivity": sensitivity_rows,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    temporary.replace(output)
    print(f"Exported aggregate study to {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=Path("data"), help="Private raw cache folder")
    parser.add_argument("--output", type=Path, default=Path("docs/study.json"), help="Public, aggregate-only JSON")
    args = parser.parse_args()
    run(args.work, args.output)


if __name__ == "__main__":
    main()
