"""Rank already-observed weekly cohorts at fixed hypothetical capacity."""

import math

import numpy as np
import pandas as pd

CAPACITIES = (15, 25, 40, 60)
RESERVATIONS = (0, 50, 100)
MIN_GROUP_N = 100
SEED = 1729


def rank_week(week: pd.DataFrame, method: str) -> pd.DataFrame:
    ranked = week.assign(tie=pd.util.hash_pandas_object(week["license"] ^ (week["week"].astype("int64") // 10**9), index=False))
    if method == "chronological":
        return ranked.sort_values(["date", "tie"])
    if method == "recency":
        return ranked.sort_values(["days_since_visit", "tie"], ascending=[False, True], na_position="last")
    if method not in {"structured", "combined"}:
        raise ValueError(f"Unknown ranking method: {method}")
    return ranked.sort_values([method, "tie"], ascending=[False, True])


def capacity_selection(ranked: pd.DataFrame, slots: int, reservation: int = 0) -> pd.Index:
    """Reserve a proportional share by prior ZIP, then fill in rank order."""
    if slots < 0 or slots > len(ranked) or reservation not in RESERVATIONS:
        raise ValueError("Invalid capacity or reservation")
    reserve = slots * reservation // 100
    if reserve == 0:
        return ranked.index[:slots]
    group_size = ranked.groupby("prior_zip").size()
    quota_floor = (group_size * reserve) // len(ranked)
    remainder = ((group_size * reserve) % len(ranked)).sort_values(ascending=False, kind="stable")
    outstanding = reserve - int(quota_floor.sum())
    quota_floor.loc[remainder.index[:outstanding]] += 1
    group_rank = ranked.groupby("prior_zip", sort=False).cumcount()
    reserved = ranked.index[group_rank.lt(ranked["prior_zip"].map(quota_floor))]
    unrestricted = ranked.index[~ranked.index.isin(reserved)][: slots - len(reserved)]
    return reserved.append(unrestricted)


def block_interval(delta: np.ndarray, slots: np.ndarray, block_size: int = 4) -> list[float]:
    """Paired circular moving-block bootstrap of weekly replay differences."""
    if len(delta) < block_size:
        raise ValueError("Evaluation must span at least one full bootstrap block")
    rng = np.random.default_rng(SEED)
    block_count = math.ceil(len(delta) / block_size)
    starts = rng.integers(0, len(delta), size=(2_000, block_count, 1))
    indices = ((starts + np.arange(block_size)) % len(delta)).reshape(2_000, -1)[:, : len(delta)]
    sampled = 100 * delta[indices].sum(axis=1) / slots[indices].sum(axis=1)
    return np.quantile(sampled, [0.025, 0.975]).tolist()


def group_audit(test: pd.DataFrame, indices: pd.Index) -> tuple[list[dict], int]:
    marked = test.assign(selected=test.index.isin(indices))
    marked["captured"] = marked["selected"] & marked["y"].eq(1)
    grouped = marked.groupby("prior_zip").agg(n=("y", "size"), fails=("y", "sum"), selected=("selected", "sum"), captured=("captured", "sum"))
    groups = [
        {
            "zip": area,
            "n": int(row.n),
            "fails": int(row.fails),
            "selection_rate": float(row.selected / row.n),
            "failure_capture": float(row.captured / row.fails) if row.fails >= 20 else None,
        }
        for area, row in grouped.iterrows()
        if row.n >= MIN_GROUP_N
    ]
    return groups, int(grouped.loc[grouped["n"].lt(MIN_GROUP_N), "n"].sum())


def evaluate_policy(test: pd.DataFrame, capacity: int, method: str, reference: str = "chronological", reservation: int = 0) -> dict:
    weekly = []
    picks = []
    for _, week in test.groupby("week", sort=True):
        slots = math.ceil(len(week) * capacity / 100)
        selected = capacity_selection(rank_week(week, method), slots, reservation)
        baseline = capacity_selection(rank_week(week, reference), slots)
        weekly.append((slots, int(week.loc[selected, "y"].sum()), int(week.loc[baseline, "y"].sum())))
        picks.extend(selected.tolist())
    slots, finds, baseline_finds = np.asarray(weekly).T
    delta = finds - baseline_finds
    groups, omitted = group_audit(test, pd.Index(picks))
    geographic = [group["selection_rate"] for group in groups if group["zip"] != "Unavailable / other"]
    selected_mask = test.index.isin(picks)
    return {
        "capacity": capacity,
        "method": method,
        "reference": reference,
        "reserve": reservation,
        "weeks": len(slots),
        "slots": int(slots.sum()),
        "finds": int(finds.sum()),
        "baseline_finds": int(baseline_finds.sum()),
        "yield_per_100": float(100 * finds.sum() / slots.sum()),
        "delta_per_100": float(100 * delta.sum() / slots.sum()),
        "delta_ci95_block4": block_interval(delta, slots),
        "delta_ci95_block8": block_interval(delta, slots, block_size=8),
        "capture_rate": float(finds.sum() / test["y"].sum()),
        "zip_selection_gap": float(max(geographic) - min(geographic)) if len(geographic) >= 2 else None,
        "no_history_selection_rate": float(selected_mask[test["history_count"].eq(0)].mean()) if test["history_count"].eq(0).any() else None,
        "groups": groups,
        "suppressed_group_rows": omitted,
    }
