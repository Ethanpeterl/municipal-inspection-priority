# Municipal Inspection Priority

**How should a city order routine inspections when it can complete only a fraction of this week’s candidate list first?**

This decision lab replays completed Chicago inspections at a fixed weekly capacity. It tests the incremental value of earlier inspector comments and quantifies the tradeoff between early failure detection and geographic coverage. The public demo uses aggregate data.

[Open the live interactive demo](https://ethanlefkowitz.com/municipal-inspection-priority/)

| Result | 2025 holdout |
| --- | ---: |
| Routine inspections in the evaluated cohort | 8,197 across 51 weeks |
| Observed failures in 2,069 slots at ~25% weekly capacity | 474 chronological · 522 recency · 662 structured · 691 structured + text |
| Additional captures per 100 slots, structured + text vs chronological | +10.49 (paired 95% block interval +7.85 to +13.07) |
| Additional captures per 100 slots from adding prior narrative | +1.40 (paired 95% block interval +0.35 to +2.48) |
| Full proportional reservation | 627 captures, with a 7.9 percentage-point ZIP selection gap vs 46.3 for unreserved model |

The model averaged 28.17% predicted risk against 22.63% observed failures. The retrospective comparison uses only visits with recorded results and preserves their outcomes as if changing their order did not change what inspectors would find. The recommendation is a prospective shadow run with updated calibration and a complete roster audit before any scheduling change.

[Decision memo](docs/memo.md) · [Study design](docs/methodology.md) · [Data dictionary](docs/data.md) · [Aggregate results](docs/study.json)

## Interactive demonstration

Run the browser interface locally using the frozen, aggregate study. It needs Python or another static web server and has no external JavaScript, font, or data dependencies.

```sh
python -m http.server 8000 --directory docs --bind 127.0.0.1
```

Open [the local demonstration](http://127.0.0.1:8000). GitHub Pages can serve the `docs/` directory directly.

![Desktop view of the policy replay](docs/images/desktop.png)

## Architecture

The [Databricks replay extension](docs/databricks.md) implements the allocation logic in Spark SQL. Local Spark matched all 1,224 scenario-week selections against Python, including the exact set of visits selected. The repository includes a Databricks notebook. Native Databricks execution is pending.

```mermaid
flowchart LR
    A[Chicago open data API] --> B[Private CSV and digest]
    B --> C[Weekly point-in-time cohort]
    C --> D[Structured logistic regression]
    C --> E[Structured features and prior comment TF-IDF]
    D --> F[Probability calibration and validation]
    E --> F
    F --> G[2025 holdout ranking and proportional reservation]
    G --> H[Paired weekly bootstrap and ZIP audit]
    H --> I[Aggregate JSON plus static demo]
```

`source.py` downloads a fixed date range and checks schema, stable inspection-ID order, publisher timestamp, and the raw SHA-256. `cohort.py` uses a backward as-of join over old records. `model.py` fits the same logistic family with and without text. `policy.py` tests how slots are allocated using identical observed cohorts and outcome labels.

## Reproduce and test

Use Python 3.13 in a fresh environment. The raw cache lives under the ignored `data/` directory.

```sh
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
python -m inspection_priority --output data/regenerated.json
python -m inspection_priority.verify docs/study.json data/regenerated.json
```

The API is mutable. A raw digest mismatch means the re-download cannot establish exact release reproduction. Keep the local CSV and manifest together for later exact reproduction. The verification command permits small numeric differences across platforms and reports differences without silently overwriting the released results.

With Node.js 22 or later, install the pinned browser test dependencies and run the responsive and accessibility checks.

```sh
npm ci
npx playwright install chromium
npm run browser-test
```

## Provenance and scope

Source data come from the [Chicago Department of Public Health Food Inspections dataset](https://data.cityofchicago.org/Health-Human-Services/Food-Inspections/4ijn-s7e5/about). The City’s [earlier forecasting work](https://chicago.github.io/food-inspections-evaluation/) and [subsequent independent geographic bias research](https://arxiv.org/abs/2108.05523) motivate explicit separation of predictive validation and allocation analysis. This study uses a later period, a different target and first-slot evaluation, and a separate historical-text ablation. It does not reproduce the City’s pilot.

Project code is [MIT licensed](LICENSE). City records follow the [publisher’s terms](https://www.chicago.gov/city/en/narr/foia/data_disclaimer.html). No row-level records, business identifiers, fitted models, or original inspector narratives ship with this repository. Study design and implementation were AI-assisted. Results are reproducible from the source through the documented pipeline.
