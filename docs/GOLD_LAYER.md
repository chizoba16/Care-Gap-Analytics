# Lab 07 — Gold analytical database

## Outcome and architecture

The six Silver labs now feed a materialized DuckDB database, `data/gold/cga_gold.duckdb`. It contains 17 tables (four dimensions, eleven fact tables and two metadata tables) and six analytical views. It is portable, self-contained, and can be opened read-only. There are no raw discharge rows, provider identifiers, restricted beneficiary records or AHRF-derived values in the public database. The selected HHS code rollups are exploratory; not a representative five-state dataset. A separate opt-in local `cga_county_private.duckdb` holds the validated ACS/AHRF county join; do not distribute it. No model trained or deployed.

```mermaid
flowchart TD
    S[Silver validated files] --> V[Verify hashes and grain]
    V --> D[Shared state, month, county and age dimensions]
    V --> F[Separate facts at source grain]
    D --> G[Gold analytical views]
    F --> G
    G --> B[Future beta and feature engineering]
```

## Fact grains and observed row counts

| Gold table | Grain | Rows |
|---|---|---:|
| fact_enrollment | state / final report month | 550 |
| fact_quality | state / Core Set year / program / measure / definition / population / methodology | 1,142 |
| fact_expenditure | state / fiscal year / program | 80 |
| fact_expenditure_lines | state / fiscal year / program / additive source row | 6,370 |
| fact_hcpcs | billing-provider state proxy / claim month / HCPCS | 401,433 |
| fact_ndc | billing-provider state proxy / claim month / NDC | 39,238 |
| fact_hcpcs_audit | national monthly quality/linkage strata | 4,384 |
| fact_ndc_audit | national monthly quality/linkage strata | 3,027 |
| fact_provider_enrollment_state | state / release (segment counts, not unique providers) | 5 |
| fact_ny_discharge_cohort | NY hospital state / year / age cohort | 2 |
| fact_county_acs | county FIPS / 2020–2024 period | 307 |

Shared dimensions: `dim_state` (5), `dim_county` (307), `dim_month` (168 calendar months 2013–2026), `dim_age_cohort` (2). Join facts to compatible dimensions, not facts directly. Fiscal year is not a calendar year; Core Set reporting year is not a service date. ACS period is a multiyear estimate. State-proxy HHS geography is not actual claims state. Never join county context to patient ZIP prefixes or allocate statewide totals to counties. Separate releases and populations are not additive. Audit tables contain source-irregular amounts and are not spending measures.

## Metric catalog and module views

`metric_catalog` documents grain, definitions and limitations, and `source_manifest` records 11 SHA-256-verified input files. The actual analytical views are:

| Module | View | Meaning |
|---|---|---|
| Care gap detection | `v_care_quality` | Published rate + direction-adjusted difference from published median only when reported and included in benchmark; positive = unfavorable; units preserved, no inferred missing numbers |
| Predictive utilization/spending | `v_expenditure_history` | Historical exact reported main expenditure totals; not a forecast |
| Utilization efficiency | `v_utilization_ny` | ED-involved discharge percentage, cost per discharge and LOS lower-bound mean; no avoidability claims |
| Utilization efficiency (exploratory) | `v_provider_proxy_monthly` | Monthly eligible published cells, lines and recorded amounts, separate HCPCS/NDC systems |
| Resource allocation | `v_resource_context` | ACS county estimates, poverty and no-vehicle shares and MOEs; NOT individual outreach priorities |
| Population health | `v_population_enrollment` | Final monthly counts, including nullable adult Medicaid and combined child Medicaid/CHIP counts |

No individual care gaps, 30-day readmissions, future ED risk or payer savings are supported. NY SPARCS uses expected primary payer and hospital location; estimated costs are not Medicaid reimbursement. Each released discharge cohort exceeds the 11-record project minimum. Keep the 120+ day stay as a lower bound. See individual lab documents for eligibility and source limitations. Maintain SPARCS attribution and applicable ODbL terms; do not reidentify or expand disclosure.

## Build, verify and query

Restore prior Silver outputs from the saved lab packages into `data/silver/`: enrollment and Core Set CSVs, CMS-64 and HHS Parquet files, SPARCS Parquet and ACS Parquet. Verify exact filenames in `build_gold.py`; source hashes are pinned by the six committed reports. Run:

```bash
python -m pip install -r requirements.txt
python build_gold.py
# Optional local research only, after rebuilding county Silver with Lab 06:
python build_gold.py --private-context
python -m unittest discover -s tests -v
```

The pipeline fails if an input is missing/altered or a Silver report is not validated. Checks include key uniqueness and non-null keys, dimension matches, net expenditure balances, reconciliation of HHS eligible cells/claim lines/amounts to their audits, SPARCS discharge and financial totals, provider segment counts, county counts, and persisted database reopen/view execution. All 30 repository tests passed. The build output remains separate from Git; [audit](../reports/gold_build.json) records source and database hashes.

```python
import duckdb
db = duckdb.connect('data/gold/cga_gold.duckdb', read_only=True)
print(db.sql('SELECT * FROM metric_catalog'))
print(db.sql('SELECT * FROM v_utilization_ny'))
```

Observed NY example: adult 475,631 discharges, 65.56% with ED involvement, mean estimated cost $26,785.88; pediatric 159,975 discharges, 26.96% with ED involvement, mean estimated cost $18,001.63. Descriptive, not adjusted for case mix or age and not a judgment of inappropriate use. 638 of 1,142 quality observations have eligible reported median comparisons; 246 have positive unfavorable differences across incompatible measures/units (no summed score or rank). All remaining comparison values are null. Distinguish source rows from people.

Exercises: query the metric catalog, count missing adult enrollment, find a single Core Set measure variant across five states, reconstruct a selected fiscal year/program net amount from additive lines, and compare the numerical result to the reported total. Never sum enrollment months as unique people or join two facts without matching grain. Next: feature engineering with temporal split and semantic constraints; no prediction targets fabricated from aggregate records.
