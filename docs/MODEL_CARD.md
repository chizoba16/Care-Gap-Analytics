# Model card — version 0.1

**2026-12-04 Lab 09 public-data research models:** fitted and evaluated fixed candidates and selected three simpler baselines using validation only. Expenditure persistence (10 FY2025 observations, MAE $1.226B, WAPE 5.58%), enrollment persistence (90 monthly observations, MAE 8,985, WAPE 0.35%), NY age/admission group median (104,635 discharges across 28 held-out facilities, MAE $19,002, WAPE 73.07%). See [evaluation and intended-use limitations](MODEL_EVALUATION_LAB09.md). Forecasts are final-vintage retrospective; NY cost estimator is research-only and unsuitable for individual decisions. No new patient-risk models or clinical validation. Prior prototype status below remains unchanged.

**2026-12-04 public-data research increment:** Lab 08 has prepared three separate regression/forecast feature schemas and frozen splits; none is trained or clinically validated. See [feature specification](FEATURE_ENGINEERING.md). This does not change the existing pediatric longitudinal prototype below. No individual ED/readmission labels are available from public aggregates.

Status: pipeline implemented; public sample insufficient for training. No fitted model released.

Intended use: reproducible method development on synthetic data, then approved retrospective research. Event predicted: any emergency encounter within 90 days, not preventability or inappropriate utilization. Missing wellness flag is a record-based proxy requiring clinical review. Under-one children excluded by the full-history requirement.

Not intended for diagnosis, treatment, eligibility decisions, benefit denial or automated utilization restrictions. No performance, savings, fairness or national impact claim is supported by this release.

Validation plan: fit development models on earlier dates; tune and calibrate using validation only; freeze specification before later held-out testing. Evaluate prevalence and naive baseline, PR-AUC, discrimination, calibration, capacity-based recall and precision. Conduct subgroup audits with uncertainty estimates and adequate counts for age, sex, race/ethnicity, geography and disability status where permitted. Review false positives and missed gaps with clinicians. External-state validation and prospective outreach evaluation are required.

Privacy: raw data ignored by Git; no patient-level results published. Real CMS data and model artifacts must remain in the approved environment unless explicitly cleared for release under the DUA. Code can be public; data and output release are separate decisions.
