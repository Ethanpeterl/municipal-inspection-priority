# Databricks replay and Spark SQL parity

This extension ports the weekly capacity replay into Spark SQL for execution in a Databricks notebook. The published scikit-learn model provides the frozen scores. Spark SQL independently applies the chronological, recency, and score-based orderings, rounds weekly capacity, allocates proportional reservations, and fills the remaining slots.

## Verified locally

Apache Spark 4.0.1 matched all **1,224 weekly selections** across **24 policies and capacity scenarios** and **51 weeks** of the 2025 holdout. The comparison checked slot counts, recorded-failure counts, and a SHA-256 digest of the complete selected set per scenario-week. No Spark-side model retraining is part of this check. The reference recreates the same **8,197-visit** holdout from the source snapshot and reconciles each scenario to the published result before export.

Use Python 3.13 and Java 17. Run from the repository root:

```sh
python -m pip install -r requirements.txt -r requirements-spark.txt
python -m inspection_priority.databricks_export --out data/spark-replay
python -m spark_replay.replay --bundle data/spark-replay
```

The exporter refuses a source digest that differs from the published study. Keep the three generated CSVs out of Git. They contain transient row keys, within-week weekday and coverage-group codes, scores, and outcome flags. They omit establishment identifiers, ZIP codes, and original note text.

The release was fitted on Windows. The full GitHub regeneration job uses Windows and keeps the published-output comparison strict. A Linux fit reproduced the source digest but diverged on some text-model outputs, so use the Windows release environment when generating the reference bundle.

## Verified in Databricks

On December 3, 2026, a Databricks Free Edition serverless notebook reported Spark 4.2.0 and reproduced all **1,224 exact selections** across **8,197 scored visits**, **24 scenarios**, and **51 weeks**. The notebook read the three generated replay files from a Unity Catalog volume and ran the same SQL and comparison against Python. Model scores came from the locally fitted published model.

## Run in a Databricks workspace

The [check notebook](../spark_replay/databricks_verify.py) calls the same [SQL](../spark_replay/policy_replay.sql) and the same comparison function as the local command.

1. Add this Git repository as a Databricks Git folder and open `spark_replay/databricks_verify.py` in the workspace. [Databricks workspace module imports](https://docs.databricks.com/aws/en/files/workspace-modules)
2. Upload `scored_holdout.csv`, `scenarios.csv`, and `expected.csv` to a directory in a Unity Catalog volume you control. [Upload files to a volume](https://docs.databricks.com/aws/en/volumes/volume-files)
3. Set the notebook's **Replay bundle directory** widget to the `/Volumes/...` directory and run the notebook. Confirmation appears as aggregate counts and an exact selected-set check. The notebook creates temporary views in the Spark session.
