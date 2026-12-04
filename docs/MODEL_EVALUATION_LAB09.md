# Lab 09 — Actual-data model training and evaluation

## Experiment L09-v1 (2026-12-04)

Three independent retrospective research tasks use the exact hashed Lab 08 feature splits. [Feature specification](FEATURE_ENGINEERING.md) defines eligibility, targets, allowed features, timing, and exclusions. No individual-risk, clinical, savings, or nationally representative claim is supported. The public-data cohort includes children and adults, while hospital cost is New York only.

## Method

Before opening test data, fit candidates on training only, including one-hot encoders and numeric scaling within scikit-learn pipelines. Fixed specifications: Ridge alpha 10; random forest 40 trees, max depth 6, minimum leaf 10 (enrollment) or 100 (hospital), seed 42, two workers; histogram gradient boosting 80 iterations, 15 leaves, minimum leaf 10 or 100, learning rate 0.08, seed 42, no early stopping. Baselines: annual last year and prior annual growth; monthly last month and same month last year; hospital global and age-band/admission-type median (training-only, fallback global median). Clip negative predictions to zero uniformly. Select minimum validation MAE (ties favor candidate order). Select best baseline using validation only. Do not refit or retune after test. Lock model identities, hashes, feature manifest hash, seed and candidate validation scores before opening any test split. Only selected and best-baseline artifacts are retained, so when they coincide, one artifact is saved. The holdout is now consumed; future tuning must use a fresh independent test set or be explicitly exploratory.

## Validation results (MAE, lower is better)

| Task | Candidate | Validation MAE |
|---|---|---:|
| Expenditure | **Last year (selected)** | $1,443,723,408 |
| | Prior growth | $1,484,859,374 |
| | Ridge | $3,185,865,614 |
| Enrollment | **Last month (selected)** | 26,500 |
| | Same month last year | 366,792 |
| | Ridge | 133,246 |
| | Random forest | 92,444 |
| | Histogram gradient boosting | 35,202 |
| Hospital cost | Global median | $16,252 |
| | **Age/admission group median (selected)** | $15,632 |
| | Random forest | $19,591 |
| | Histogram gradient boosting | $19,625 |

All three selected methods are baselines, not complex ML models. The persistence rules need no learned parameters; the group median is fitted to training. Candidate ML models were actually trained and validation-scored but not selected. This is a valid negative finding, not a reason to tune against the holdout. Annual selection MAE weights large dollar series more heavily than smaller programs; report program/state results rather than claiming universal superiority. Annual sample is unusually small and only one held-out fiscal year.

## Held-out results (selected method = best baseline)

| Task | Test n | MAE | RMSE | WAPE | Mean signed error (prediction − actual) |
|---|---:|---:|---:|---:|---:|
| Expenditure, FY2025 | 10 | $1.226B | $1.934B | 5.58% | −$1.225B |
| Enrollment, Jan 2025–Jun 2026 | 90 | 8,985 | 12,476 | 0.35% | +6,827 |
| NY estimated hospital cost | 104,635 | $19,002 | $74,080 | 73.07% | −$13,402 |

MAE is average absolute error, RMSE emphasizes large misses, WAPE is sum absolute errors / sum absolute actuals ×100 (not accuracy or probability). Forecasts are rolling one-step, final-vintage retrospective, not live forecasts or release-vintage backtests. No reliable temporal uncertainty estimate from these few periods; report observed errors with sample sizes, not confidence claims. The cost model has a facility-cluster bootstrap 95% MAE interval of $12,968–$25,081 (28 held-out facilities; 1,000 draws, seed 42). This is conditional on the held-out hospital sample and does not establish external clinical validity.

### Subgroup evaluation

- Enrollment state WAPE: MD 0.45%, NJ 0.32%, NY 0.28%, PA 0.35%, VA 0.54%; each 18 months.
- Expenditure: one observation per state/program; report case-level absolute error and WAPE in the JSON, not robust group estimates. NY administration error 26.97%, PA administration 23.07%; overall WAPE hides these differences.
- Hospital cost: adults n=72,473, MAE $20,142, WAPE 70.30%; pediatric n=32,162, MAE $16,434, WAPE 82.00%. Cost underestimation and limited age/admission features make it unsuitable for individual budgeting, utilization restriction or care decisions. No race/sex fairness claim or patient-linkage validation.

## Reproduction and deployment gate

```bash
python -m pip install -r requirements-lab09.txt
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python train_models.py --output data/models/lab09_reproduction --report reports/lab09_reproduction.json
python -m unittest discover -s tests -v
```

Restore nine files from Lab 08 to `data/features/`; exact hashes are validated. Reproduction is an audit of frozen results, not fresh evaluation. Python 3.12.16, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0, DuckDB 1.4.4; separate pins avoid changing the earlier prototype. [Full evaluation](../reports/model_evaluation_lab09.json) contains candidate metrics, selection lock and subgroup results. All 38 tests passed. Model bundle holds only selected artifacts, lock and documentation; load joblib only from trusted verified sources. No record-level predictions or source data distributed with this package. Any future beta must distinguish descriptive public measures, historical backtests, and research-only estimates; hospital cost output should not be presented as reliable individual prediction. No live deployment or clinical validation occurred.
