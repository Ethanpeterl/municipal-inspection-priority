# Databricks notebook source
# MAGIC %md
# MAGIC # Inspection replay parity
# MAGIC Enter the Unity Catalog volume directory containing the three generated replay CSVs.

# COMMAND ----------

from spark_replay.replay import verify

dbutils.widgets.text("bundle", "", "Replay bundle directory")
bundle = dbutils.widgets.get("bundle").strip()
if not bundle.startswith("/Volumes/"):
    raise ValueError("Provide a Unity Catalog directory such as /Volumes/catalog/schema/volume/replay.")

print(verify(spark, bundle))
