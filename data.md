# Data and attribution

The Chicago Department of Public Health publishes [Food Inspections](https://data.cityofchicago.org/Health-Human-Services/Food-Inspections/4ijn-s7e5/about). The [publisher metadata](https://data.cityofchicago.org/api/views/4ijn-s7e5) identifies the license as `SEE_TERMS_OF_USE`. The [City terms](https://www.chicago.gov/city/en/narr/foia/data_disclaimer.html) take precedence over this repository’s MIT code license. The application displays the publisher’s reuse notice. The public-study export contains aggregate measures only.

## Raw data contract

| API column | Role |
| --- | --- |
| `inspection_id` | Unique record ID, stable paging cursor and duplicate resolution |
| `license_` | Positive establishment license, used as a history key |
| `inspection_date` | City-reported date used for chronology, cohort and as-of joins |
| `inspection_type` | Current cohort restricted to routine Canvass inspections |
| `results` | Fail, Pass or Pass w/ Conditions; other statuses lack an eligible label |
| `risk` | Prior city risk classification, encoded 1–3 if present |
| `zip` | Prior 606xx ZIP. Other codes and missing values are allocated as Unavailable / other |
| `violations` | Prior recorded descriptions and free-text observations. Only comment segments are used |

The source query downloads eight columns, July 1, 2018 inclusive through December 29, 2025 exclusive, in ID order. The release snapshot was retrieved on December 3, 2026 UTC. It contains 131,318 rows and raw SHA-256 `481133239f57d6fe8e740e46fd6fe664082e79aa905a4d6ad39df6b2a0c4d9ca`. Row count, timing and hash are in [study.json](study.json). The 21,522 rows lacking an eligible license and/or result, 17 selected-content duplicates and 218 ambiguous same-license/same-day rows are removed, leaving 109,561 candidate history rows.

## Cohort and public structure

| Derived field | Meaning |
| --- | --- |
| `week`, `cutoff` | Monday of the replay week, then the strict as-of cutoff |
| `last_visit` | Latest eligible visit strictly before cutoff for the same positive license |
| `history_count`, `smoothed_fail_rate` | Eligible accumulated history and shrinkage estimator |
| `last_fail`, `last_conditional` | Indicators for most recent eligible outcome |
| `days_since_visit` | Days from the latest eligible record to replay Monday |
| `prior_risk`, `prior_zip` | Values from most recent eligible visit, with missingness handled explicitly |
| `text`, `has_comment` | Cleaned comment words from most recent eligible visit, plus availability indicator |
| `y` | One for Fail, zero for completed Pass or Pass w/ Conditions |
| `period` | Fit, calibration, validation or holdout according to Monday |

The inspection-level frame is built in memory and never exported. Public JSON contains split counts, study metrics, structured model coefficients, and pooled weekly scenario results. No establishment rankings, raw comments, IDs or vocabulary are exported.
