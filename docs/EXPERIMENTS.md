# Model experiment register

The existing pediatric prototype evaluation is recorded in `../reports/evaluation.json` and `MODEL_CARD.md`. Its public synthetic sample did not meet the minimum training requirements. No new model has been trained for the five-state scope.

For each future experiment, record:

| Field | Required evidence |
| --- | --- |
| Experiment identifier and date | Unique ID and execution date |
| Research question and outcome | Prediction target, horizon, population and intended use |
| Data | Source versions, eligibility, observation period, sample counts and exclusions |
| Reproducibility | Code commit, run command, dependencies and random seed |
| Features and splits | Feature availability at prediction time, leakage checks and train/validation/test dates |
| Baseline and model | Algorithms, hyperparameters and selection criteria |
| Results | Appropriate accuracy, uncertainty, calibration, subgroup and state results |
| Interpretation | Limitations, generalizability, fairness concerns and next decision |

Forecasts should be compared against a simple historical or seasonal baseline. Classification models should include discrimination, precision/recall and calibration. Record failed or skipped experiments as such.

## 2026-12-04 — L08 feature specification, pre-training

Three research tasks specified and frozen, see [definitions and planned baselines](FEATURE_ENGINEERING.md) and [split/hash audit](../reports/feature_build.json). Expenditure (30/20/10) FY 2020–22/2023–24/2025; Medicaid enrollment (335/60/90) 2018–23/2024/2025–Jun 2026; NY estimated discharge cost (426,568/101,762/104,635), deterministic facility split. No fitting, hyperparameter selection, test scoring or performance claims. All transformations requiring learned parameters must be fit only on training. Report per-state/program or age-cohort error and uncertainty/limitations in L09.

## 2026-12-04 — L09-v1 evaluation

Completed three tasks, using frozen feature hashes and validation-only minimum MAE selection; candidate specifications, seed 42, observed versions, all validation metrics, lock hash, test and subgroup metrics in [evaluation report](../reports/model_evaluation_lab09.json) and [Lab 09](MODEL_EVALUATION_LAB09.md). Selected persistence and group median, no complex model selected. No patient-level predictions, no external/clinical validation, no cost savings claims. Holdout consumed by this experiment.
