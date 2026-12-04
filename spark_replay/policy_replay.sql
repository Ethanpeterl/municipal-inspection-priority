-- Match the Python replay using the same frozen predictions, anonymous keys, and scenarios.
WITH cohort AS (
    SELECT c.*, s.scenario_id, s.capacity, s.method, s.reservation
    FROM scored_holdout AS c
    CROSS JOIN replay_scenarios AS s
),
ranked AS (
    SELECT *,
        count(*) OVER (PARTITION BY scenario_id, week) AS candidates,
        count(*) OVER (PARTITION BY scenario_id, week, coverage_group) AS group_size,
        row_number() OVER (
            PARTITION BY scenario_id, week
            ORDER BY
                CASE WHEN method = 'chronological' THEN visit_day END ASC NULLS LAST,
                CASE WHEN method = 'recency' THEN days_since_visit END DESC NULLS LAST,
                CASE WHEN method = 'structured' THEN structured END DESC NULLS LAST,
                CASE WHEN method = 'combined' THEN combined END DESC NULLS LAST,
                tie_order
        ) AS rank_all
    FROM cohort
),
capacity AS (
    SELECT *,
        CAST(ceil(candidates * capacity / 100.0) AS INT) AS slots,
        row_number() OVER (PARTITION BY scenario_id, week, coverage_group ORDER BY rank_all) AS rank_group
    FROM ranked
),
allocation AS (
    SELECT *, CAST(floor(slots * reservation / 100.0) AS INT) AS reserve_slots
    FROM capacity
),
groups AS (
    SELECT DISTINCT scenario_id, week, coverage_group, reserve_slots,
        CAST(floor(group_size * reserve_slots / candidates) AS INT) AS quota_floor,
        pmod(group_size * reserve_slots, candidates) AS remainder
    FROM allocation
),
quotas AS (
    SELECT scenario_id, week, coverage_group,
        quota_floor + CASE WHEN row_number() OVER (
            PARTITION BY scenario_id, week ORDER BY remainder DESC, coverage_group
        ) <= reserve_slots - sum(quota_floor) OVER (PARTITION BY scenario_id, week) THEN 1 ELSE 0 END AS quota
    FROM groups
),
reserved AS (
    SELECT a.*, a.rank_group <= q.quota AS is_reserved
    FROM allocation AS a
    JOIN quotas AS q USING (scenario_id, week, coverage_group)
),
filled AS (
    SELECT *, sum(CASE WHEN is_reserved THEN 0 ELSE 1 END) OVER (
        PARTITION BY scenario_id, week ORDER BY rank_all ROWS UNBOUNDED PRECEDING
    ) AS unrestricted_rank
    FROM reserved
),
selected AS (
    SELECT *
    FROM filled
    WHERE is_reserved OR unrestricted_rank <= slots - reserve_slots
)
SELECT scenario_id, week, count(*) AS slots, sum(y) AS finds,
    sha2(concat_ws(',', transform(sort_array(collect_list(row_key)), x -> cast(x AS STRING))), 256)
        AS selection_sha256
FROM selected
GROUP BY scenario_id, week
