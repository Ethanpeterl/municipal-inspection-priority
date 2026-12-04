"""Run and verify the same SQL in local Spark or a Databricks notebook."""

import argparse
import json
from pathlib import Path

from pyspark.sql import SparkSession

HOLDOUT_SCHEMA = (
    "row_key LONG, week DATE, visit_day INT, tie_order INT, coverage_group INT, "
    "days_since_visit DOUBLE, structured DOUBLE, combined DOUBLE, y INT"
)
SCENARIO_SCHEMA = "scenario_id INT, capacity INT, method STRING, reservation INT"
REFERENCE_SCHEMA = "scenario_id INT, week DATE, slots LONG, finds LONG, selection_sha256 STRING"


def verify(spark: SparkSession, bundle: str) -> dict:
    """Compare weekly slot counts, failure counts and the exact selected visit set."""
    def table(filename: str, schema: str):
        return spark.read.schema(schema).options(header=True, mode="FAILFAST").csv(
            f"{bundle.rstrip('/')}/{filename}"
        )

    holdout = table("scored_holdout.csv", HOLDOUT_SCHEMA)
    scenarios = table("scenarios.csv", SCENARIO_SCHEMA)
    holdout.createOrReplaceTempView("scored_holdout")
    scenarios.createOrReplaceTempView("replay_scenarios")
    expected = table("expected.csv", REFERENCE_SCHEMA)
    query = Path(__file__).with_name("policy_replay.sql").read_text(encoding="utf-8")
    actual = spark.sql(query)
    comparable = ["scenario_id", "week", "slots", "finds", "selection_sha256"]
    expected_rows = sorted(tuple(row) for row in expected.select(*comparable).collect())
    actual_rows = sorted(tuple(row) for row in actual.select(*comparable).collect())
    scenario_count = scenarios.count()
    week_count = holdout.select("week").distinct().count()
    if not expected_rows or len(expected_rows) != scenario_count * week_count or actual_rows != expected_rows:
        raise ValueError(f"Weekly selections differ. Spark rows: {len(actual_rows)}, reference rows: {len(expected_rows)}.")
    return {
        "spark_version": spark.version,
        "scored_visits": holdout.count(),
        "scenarios": scenario_count,
        "weeks": week_count,
        "weekly_selections_matched": len(actual_rows),
        "exact_selected_visit_set": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    options = parser.parse_args()
    with SparkSession.builder.master("local[2]").appName("Inspection replay parity").config(
        "spark.ui.enabled", "false"
    ).config("spark.sql.shuffle.partitions", "8").getOrCreate() as spark:
        print(json.dumps(verify(spark, options.bundle.resolve().as_uri())))


if __name__ == "__main__":
    main()
