# Lab 08 — Feature engineering and frozen evaluation splits

## Objective

Prepare three actual-data research tasks without fitting models. Inputs are the hash-verified [Gold database](GOLD_LAYER.md) and [NY SPARCS Silver](SPARCS_CLEANING.md). The Gold aggregates cannot supply individual longitudinal labels. No HHS proxy, county ACS/AHRF, or quality-rate data are used as predictive inputs: their grain, geography, time period, availability or permissions are incompatible with the proposed targets. Do not infer adult-only expenditures or beneficiaries from all-age counts.

## Task A — Annual expenditure forecast

Grain: state × program × target federal fiscal year. Predict the next year's nominal reported main net expenditure (USD), separately identified medical assistance and administration. From 80 reported totals (2018–2025), require two preceding exact fiscal years with positive expenditure: 60 eligible, 20 initial years excluded. Predictors: `state`, `program`, `target_fiscal_year`, `lag1_usd`, `lag2_usd`, `prior_growth=(lag1-lag2)/lag2`. Target `target_expenditure_usd`; latest feature fiscal year and split are audit fields. Target-year known calendar information is allowed, target-year realized spending is not a feature. Fiscal and calendar periods are not interchangeable. Only 30 training rows: prioritize persistence (lag1) and prior-growth baseline; complex models may overfit. No inflation adjustment, causal inference or age-specific costs.

## Task B — Monthly Medicaid enrollment forecast

Grain: state × target calendar month. Predict the next monthly final Medicaid-only enrollment count, excluding CHIP (all ages). Inputs `state`, month of year, exact 1-, 2-, 3- and 12-month lag counts, and mean of the three most recent preceding months. Target `target_enrollment`. Require all listed dates and non-null values; no interpolation, forward fill or row-offset lag that crosses a missing month. Of 550 final observations, 485 are eligible and 65 excluded due to unavailable required history/values. Compare lag1 and lag12 seasonal persistence. No unique annual beneficiary counts, no adult extrapolation. Both forecast tasks use retrospective final reports, not historical release vintages: period-order leakage is controlled but real publication delay and revision leakage are not verified. Evaluation is rolling one-step (actual earlier labels may become later lags), not a fixed-origin multi-period forecast.

## Task C — NY discharge estimated-cost regression

Grain: published 2024 inpatient discharge with Medicaid as primary expected payer. Target `target_estimated_cost_usd` (hospital estimate, not reimbursement). Use only reported age band and admission type as predictors. Exclude facility, discharge diagnosis/procedure, APR severity/risk/DRG, ED indicator, length of stay, charges, disposition and cost-derived flags; these may be unavailable at a proposed prediction time or directly encode outcomes. Restrict this task to retrospective cost estimation using the released age/admission descriptors; cannot independently verify admission-time availability from public records. Exclude 2,641 redacted-facility rows because group isolation is not possible, preserve all other 632,965 rows including duplicates and zero costs. `facility_group` is only split metadata; `age_cohort` is audit metadata. Freeze split via first byte of SHA-256 of `CGA-L08-v1:` plus permanent facility ID; <179 train, <217 validation, otherwise test. The groups are disjoint (141/35/28 facility IDs). This is cross-sectional hospital-ID holdout, not temporal or unique-patient holdout; related hospital systems/patients may span IDs. No individual risk prediction, unsafe clinical or benefit decisions, or causal savings claims. Compare training-only global median and age/admission-type group median with fallback; MAE/RMSE and error by age cohort, uncertainty clustered by facility if feasible. Retain SPARCS attribution and comply with [ODbL](https://opendatacommons.org/licenses/odbl/1-0/); use minimized records for research only, do not reidentify or publish record-level results.

## Frozen splits (before fitting)

| Task | Train | Validation | Test |
|---|---:|---:|---:|
| Expenditure | 30 (FY 2020–22) | 20 (FY 2023–24) | 10 (FY 2025) |
| Enrollment | 335 (Jun 2018–Dec 2023) | 60 (2024) | 90 (Jan 2025–Jun 2026) |
| Discharge cost | 426,568 (141 facilities) | 101,762 (35 facilities) | 104,635 (28 facilities) |

Use only train to fit any encoders, scaling, imputation or models. Validation selects model/hyperparameters; freeze a specification before opening test for scoring. For forecast evaluation, report MAE, RMSE, weighted absolute percentage error (when denominator positive) and per-state/program errors, with uncertainty and small-sample limits. No test performance has been calculated. Use the explicit feature whitelist in `build_features.py`, never all columns by default. No fitted transformations are produced in this lab.

## Reproduce and practice

```bash
python -m pip install -r requirements.txt
python build_features.py
python -m unittest discover -s tests -v
```

Restore `data/gold/cga_gold.duckdb` and `data/silver/sparcs_ny_2024_medicaid_clean.parquet` from previous lab bundles. The pipeline verifies both against committed hashes, creates nine train/validation/test Parquet files under `data/features/`, checks exact joins, unique forecast grains, missing required inputs, strict earlier feature periods, nonoverlapping target splits, facility-group isolation, and complete export equality. [Report](../reports/feature_build.json) has split counts, hashes and explicit features. All 34 repository tests passed.

```python
import duckdb
db=duckdb.connect()
print(db.sql("SELECT state, target_month, lag1_enrollment, target_enrollment FROM read_parquet('data/features/enrollment_train.parquet') ORDER BY state,target_month LIMIT 10"))
```

Exercises: explain why exact date joins differ from `LAG()` across gaps; compare lag1 to target using train only; identify target leakage if current discharge charges are used; explain why hospital group split is different from random row splitting; inspect train cohort counts without opening test labels. Next: train baselines and candidate models, compare validation performance, then evaluate held-out sets once. Individual care gaps, ED risk, repeat ED and readmission models remain pending approved longitudinal data. Resource allocation and quality analytics remain descriptive, not model targets.
