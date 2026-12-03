# Decision memo for inspection operations

## Recommendation

Run a shadow evaluation of full proportional reservation and the structured-only comparator on the current eligibility roster. Keep required inspections and schedules under existing operating policy while the evaluation runs.

## Evidence

The evaluation reorders 8,197 historically completed routine visits in 51 weeks. At the earliest roughly one-quarter of each week’s visits, the unreserved model combining historical structured fields with inspector comments captures 691 previously observed Fail outcomes. Historical visit-day order captures 474 and structured-only scoring captures 662 in the same 2,069 slots. At full proportional reservation the model captures 627. That is 7.39 more observed failures per 100 slots than historical order, with a paired four-week block interval of 5.19 to 9.29.

Full reservation gives up 64 captures relative to unconstrained scoring in this replay. Across eligible known prior ZIPs, it lowers the highest-to-lowest selection share gap from 46.3 to 7.9 percentage points. Fifty-percent reservation saves most of the unrestricted yield but gives up much less of the selection gap, which remains 40.2 points. No-history candidates remain underrepresented relative to historical ordering, warranting a separate audit. Historical order may embed current operational priorities and the simulated capacity omits travel and duty constraints.

## Alternatives

| Path | Benefit | Cost or uncertainty |
| --- | --- | --- |
| Continue historical scheduling | Familiar process and required deadlines | Need a prospective comparator before judging incremental value |
| Pilot structured-only ranking in shadow | Simpler input governance and documentation | Captured 29 fewer observed failures than unconstrained narrative in replay; coverage still requires review |
| Pilot full proportional reservation in shadow | Strongest observed geographic coverage of the tested reservations | Lower yield than unconstrained model; reservation inherits current cohort composition |
| Start a live controlled scheduling pilot | Can test decision impact and feasibility | Premature without eligibility, calibration and operational validation |

## Gate to a live study

Assemble all eligible sites and mandatory deadlines, and record uninspected candidates even when their outcomes are unknown. Review whether the model has adequate coverage for facilities with little history and inspect probability drift. The combined model’s average prediction was 28.17% versus 22.63% Fail outcomes on the holdout. Establish the terms of a controlled rollout with supervisors, including safety overrides, a coverage floor for initially unobserved cases, and sample sizes for comparing yield and completion of required visits. Restore the existing queue immediately if mandated visits or access targets degrade.

The replay estimates within-week detection yield on historical completed visits. It gives no measured change in real inspection schedules, enforcement outcomes, or illnesses.
