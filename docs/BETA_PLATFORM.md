# Lab 10 — Care Gap Analytics research beta

**Published 2026-12-04, owner-private:** [Research beta](https://care-gap-analytics-research-beta.alertgrouse6.chatgpt.site). Publication succeeded. Invite authorized beta reviewers in the next milestone; no independent users or feedback yet. Hosted source commit `7ce6020bbd534595cc6b3df3adc85538d0ce8086`, snapshot `L10-v1`.

## Implementation

Static HTML/CSS/JavaScript dashboard; `export_beta.py` validates the Gold database hash and completed Lab 09 report, then queries only approved views and columns. Snapshot includes five state records, 550 final monthly enrollment reports, 80 main net financial totals, 1,142 quality observations, two NY discharge cohorts, 307 ACS counties, six metric catalog entries and aggregate held-out metrics. No individual discharge rows, provider IDs, HRSA licensed context, private data, or credentials are hosted. HHS exploratory attribution is not included because of representativeness concerns. Source JSON is built, not tracked in the external Git repository.

| Interface | Scope |
|---|---|
| Overview | FY2025 medical assistance, latest final June 2026 Medicaid counts, quality coverage and county count; state filter |
| Care quality | 2024 Core Set; program/search filters, measure definition, population, methodology, units, missing status and signed benchmark differences |
| Expenditure | 2018–2025 fiscal-year and program filters; main net total and funding split |
| Hospital utilization | 2024 NY-only adult/pediatric cohort counts, ED involvement, estimated costs and LOS lower bound; unavailable notice outside NY |
| Resource context | ACS county FIPS, poverty/no-vehicle shares with MOEs and household income; general residents, not patients |
| Enrollment | Final monthly reports, Medicaid/CHIP and age counts remain distinct, missing values null |
| Model evaluation | Selected baseline MAE, RMSE, WAPE and sample size; historical backtests, not live forecasting |
| Ask CGA | Browser-local deterministic question patterns, selected state or explicitly matched state; supported enrollment, spending, hospital, quality, county coverage and validation questions. Not generative AI/NL-to-SQL. Unsupported years and individual-risk requests refused. Limited intent matching, not a general question-answering service; check stated scope and source. |
| Beta feedback | Role (optional), 1–5 usability rating, free text warning not to include personal/patient info; download JSON for manual delivery. No central collection or telemetry. A synthetic QA submission is not independent beta evidence. |

CSV reflects displayed filters (overview exports FY2025 medical assistance rows); no uncontrolled SQL. No collection of questions, patient info or feedback on server. Private owner-only initially; do not broaden audience without an access decision. A future generative assistant must enforce validated data retrieval, scope checks, citations and explicit abstention, then be evaluated separately. No medical advice, readmission risk, individually predicted costs, savings, fraud, care gap counts, or care interventions.

## Run locally

```bash
python -m pip install -r requirements.txt
python export_beta.py --output beta/data.json
python -m http.server 8000 --directory beta
# Open http://localhost:8000
python -m unittest discover -s tests -v
node --check beta/app.js
```

Gold database and report must match previous milestone. Do not put `beta/data.json` in Git. Retain attribution and applicable SPARCS ODbL conditions. UI source lives in `beta/`. Verified snapshot SHA-256 `8b6b64577e7e99a3f9473c9ac5f813e2e7d1026eb4cc94465f142e6fef5e183f`. Browser QA: overview rendered, state filter NJ correctly rejected unavailable hospital data, quality search AAB-AD produced six rows, example NY enrollment and FY2024 spending answered with sources, unsupported FY2027 refused, three evaluation rows shown, feedback JSON download triggered. Fixed long expenditure card display and FY token parsing before publication. 40 unit tests and JS syntax passed. The deployed version was verified by successful native deployment result; no independent beta validation yet.

## Next milestone — independent beta evaluation

Obtain permission/access for reviewers; design non-clinical tasks (state filters, quality measure interpretation, spending query, export, unsupported request, feedback). Collect consent and anonymized evaluations, record task success and usability rating, review discrepancies and improve. Separate observation from actual health impact. Do not claim deployment alone establishes a clinical or policy benefit.
