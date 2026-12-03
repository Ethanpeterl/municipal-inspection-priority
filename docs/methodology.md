# Methodology

## Decision and study design

The decision maker is a municipal food-protection operations supervisor. The study estimates how many historically recorded **Fail** outcomes fall within the first `ceil(capacity × cohort size)` visits per Monday–Sunday week. Every policy orders the same reference list of historically completed, positive-license Canvass visits with a known outcome. The replay uses stable deterministic tie-breaking. The target pertains to inspection records and depends on inspector findings. It cannot establish true safety, days of exposure, workload reduction, or causal effects from live scheduling.

Three study questions guide the evaluation. Does a probability ranking outperform historical visit-day order and a longest-since-visit rule at 25% nominal weekly capacity? Does adding historical narrative improve held-out discrimination and slot yield beyond structured features? How much does proportional reservation reduce geographic dispersion and what detection yield does the policy give up?

## Cohort and timestamps

Raw visits run from July 1, 2018 through December 28, 2025. The City changed reporting procedures on July 1, 2018. Rows without a positive food-license ID or without Pass, Pass w/ Conditions, or Fail are excluded. Exact duplicates across the selected content fields keep the smallest unique inspection ID. All remaining ambiguous same-license/same-day rows are excluded because time-of-day order is unavailable. Candidate visits are the earliest known-outcome Canvass per license per week. Other valid inspection types may enter history to reflect earlier knowledge.

For a Monday week start `w`, every feature comes from inspection dates strictly before `w − 14 days`. This also excludes records on that cutoff date. Historical publication timestamps were unavailable. The 14-day buffer is an assumed proxy for availability, so we refit at 0 and 30 days. ZIP comes from the latest eligible history row and is used solely for allocation and auditing. Candidate inspection date is used solely for cohort membership and the chronological comparator. License ID is a join and deterministic tie key. Candidate result provides the label. Candidate text, facility fields, ZIP and risk classification are never features.

| Period | First Monday | Last Monday | Rows | Failures |
| --- | --- | --- | ---: | ---: |
| Base model fit | 2020-01-06 | 2022-12-26 | 18,922 | 4,859 |
| Probability calibration | 2023-01-02 | 2023-12-25 | 7,248 | 2,005 |
| Model selection | 2024-01-01 | 2024-12-30 | 8,647 | 2,008 |
| Holdout | 2025-01-06 | 2025-12-22 | 8,197 | 1,855 |

Time splits permit repeated licenses to reflect repeat use. The study measures future-date performance under the same reporting system. It does not validate transfer to new establishments or cities. Seventy holdout visits had no qualifying prior history. The studied holdout includes 51 complete Monday–Sunday weeks and excludes December 29 onward.

## Models and diagnostics

A constant comparator predicts 2023 failure prevalence. Structured logistic regression uses prior count, smoothed cumulative failure rate `(prior fails + 1) / (prior count + 4)`, recent outcome, days since visit, historical city risk category, and comment availability. Numeric inputs use fitting-only median imputation, missingness indicators and scaling. The risk code is ordinal. The combined model adds TF-IDF from up to 500 whitespace-delimited words across the most recent historical report’s comment segments. It excludes the headings and removes numeric and punctuation characters. Unigrams and bigrams appearing in at least 15 fit documents are eligible, with a 3,000-feature limit. Vocabulary and IDF use only model-fit rows. Both base models use L2-logistic regression with `C=0.1`, fixed architecture and no holdout parameter search.

Each base estimator’s signed linear score passes into a separately fit Platt-style logistic calibrator using only 2023 labels. The validation rule chooses the combined model when average precision is at least as high and Brier error is at most as high as the structured baseline. Table values report probabilities generated without refitting on validation or holdout. Average precision summarizes threshold-dependent ranking precision and recall. ROC AUC estimates ordering between a positive and negative, with half credit for ties. Brier score measures squared probability error and mixes discrimination and calibration. The published fixed-bin reliability table shows calibration drift despite the Brier improvement. Subgroup and probability bins are descriptive.

| Model | 2024 AP | 2024 Brier | 2025 AP | 2025 ROC AUC | 2025 Brier | Average 2025 prediction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2023 base rate | .2322 | .18027 | .2263 | .5000 | .17762 | 27.66% |
| Structured | .3128 | .17542 | .3049 | .6152 | .17299 | 27.84% |
| Structured + narrative | .3271 | .17418 | .3173 | .6279 | .17220 | 28.17% |

## Replay and uncertainty

Chronological ranks by historical date then tie key, because within-day order is absent. Recency selects the longest time since last eligible visit and sends no-history cases to the end. Both model policies rank by probability. For proportional reservation, the available share of weekly slots is distributed across prior-ZIP groups in proportion to their size, using largest remainder and a stable lexical tiebreaker. Fill reservations by descending score within ZIP, then fill free slots in global score order. No policy schedules inspections or changes mandatory inspection frequency. No-history/unknown-ZIP grouping is explicit. Its allocation and error profile need separate review.

Yields are pooled counts per pooled slots. For a 95% interval, resample paired week-level differences and slot counts across 2,000 circular moving-block draws. Each draw uses blocks of four consecutive weeks and is truncated to the observed 51-week length. Repeating with eight-week blocks probes sensitivity to serial dependence. This conditions on the models, historical observation process and time range. It cannot quantify deployment or sampling uncertainty beyond this historical replay. There are no multiple-testing claims. The 25% scenario is the main example and capacity/reservation settings are tradeoff exploration.

| At ~25% weekly capacity | Failures in 2,069 slots | Yield / 100 | Difference / 100 vs chronological | 95% four-week interval |
| --- | ---: | ---: | ---: | --- |
| Chronological | 474 | 22.91 | 0 | Reference |
| Recency | 522 | 25.23 | +2.32 | +0.15 to +4.58 |
| Structured | 662 | 32.00 | +9.09 | +6.57 to +11.66 |
| Structured + narrative | 691 | 33.40 | +10.49 | +7.85 to +13.07 |
| Narrative model, 50% reservation | 686 | 33.16 | +10.25 | +7.82 to +12.54 |
| Narrative model, 100% reservation | 627 | 30.30 | +7.39 | +5.19 to +9.29 |

Compared with structured-only scoring, narrative adds 29 observed captures, or +1.40 per 100 slots (95% interval +0.35 to +2.48). Under eight-week blocks, the unconstrained result against chronological order is +7.80 to +13.01, and full reservation is +5.66 to +9.07. Zero- and 30-day buffer refits produce +10.49 and +10.20 per 100 slots against chronological order, respectively. Older records may still have been added or edited later, so none of the buffers establishes true availability.

## Coverage and accountability

Report selection share by historical ZIP for groups with at least 100 holdout candidates and suppress failure capture when a ZIP records fewer than 20 Fail outcomes. In the ~25% scenario, the max-minus-min selection rate across eligible known ZIPs is 22.5 points for historical order, 46.3 for unrestricted combined, 40.2 for 50% reservation and 7.9 for full reservation. Selection rates for the 70 no-history cases were 32.9% historical, 14.3% unrestricted combined and 20.0% full reservation. The reservation inherits the spatial mix of the observed cohort. It cannot establish equitable access for Chicago establishments, neighborhoods or residents. ZIP is an imperfect proxy for geography and says nothing by itself about underlying needs. Prior text can reflect inspector writing style, scrutiny and reporting practice.

Use a live eligibility roster, due dates, required minimum frequencies, supervisor overrides, assignment and routing data, verified availability timestamps and randomized audit slots before applying the policy prospectively. Log both candidate sets and reasons for every dispatch override. Recalibrate on a representative temporal slice, monitor calibration intercept and error, missingness, access, and cohort-specific drift. Compare conventional scheduling with a prespecified controlled rollout only after shadow metrics and local operational/legal requirements are met.

## Sources

- [Chicago Department of Public Health Food Inspections dataset](https://data.cityofchicago.org/Health-Human-Services/Food-Inspections/4ijn-s7e5/about)
- [City of Chicago Food Inspection Forecasting project](https://chicago.github.io/food-inspections-evaluation/)
- [Hindsight Analysis of the Chicago Food Inspection Forecasting Model](https://arxiv.org/abs/1910.04906)
- [Fair Decision-Making for Food Inspections](https://arxiv.org/abs/2108.05523)
