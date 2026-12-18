# Development and evidence roadmap

## Current project direction

The platform covers both pediatric and adult Medicaid populations in NY, NJ, MD, VA and PA. Start with public data acquisition, a common state-aware data schema, quality assessment, and age-appropriate population measures. Develop all five modules defined in the [project scope](planning/PROJECT_SCOPE.md). Expand to longitudinal individual-level analysis when authorized data are available.

**Milestone 1 status — in progress:** CMS quality and enrollment acquisition and SQLite database foundation complete ([documentation](PUBLIC_DATA_FOUNDATION.md)); CMS-64 and HHS provider spending releases acquired and verified ([spending documentation](SPENDING_DATA_FOUNDATION.md)); provider enrollment, NY hospital discharges and five-state county context acquired ([context documentation](CONTEXT_DATA_FOUNDATION.md)). Next profile HHS, evaluate geographic attribution and integrate CMS financial and county data. Four states' discharge-level data and TAF access remain pending.

## Milestone 2 — data profiling, cleaning and validation (in progress)

1. CMS enrollment — completed: [lab and validation report](ENROLLMENT_CLEANING.md).
2. CMS Child and Adult Core Sets — completed: [lab and validation report](CORE_SETS_CLEANING.md).
3. CMS-64 expenditure — completed: [lab and validation report](CMS64_CLEANING.md).
4. HHS spending and provider enrollment — completed initial Silver audit and exploratory proxy rollups: [lab](HHS_PROVIDER_CLEANING.md); linkage sensitivity and code-reference validation remain before inference.
5. NY SPARCS — completed: [lab and validation report](SPARCS_CLEANING.md); other four states' discharge access pending.
6. Census ACS and HRSA — completed selected county context cleaning and exact join: [lab](COUNTY_CONTEXT_CLEANING.md); AHRF reuse permissions remain a condition for broader distribution.
7. Gold database — completed: [lab and validation](GOLD_LAYER.md); six views and metric catalog, private AHRF database separated.
8. Feature engineering — completed: [lab and frozen split report](FEATURE_ENGINEERING.md); three public-data research targets, no trained models.
9. Model evaluation — completed initial comparison and frozen holdout: [Lab 09](MODEL_EVALUATION_LAB09.md); three baselines selected, hospital cost unsuitable for individual use.
10. Research beta — built and published owner-private: [Lab 10](BETA_PLATFORM.md); grounded pattern-based Q&A, aggregate dashboard and feedback export.
11. Independent beta evaluation is ready for recruitment. [Protocol, scoring key and invitation draft](BETA_EVALUATION.md). Reviewer access and completed sessions are pending.

## Existing pediatric prototype development steps

1. Obtain a larger pediatric synthetic cohort with documented Medicaid coverage; freeze generator version, configuration and seed. Do not broaden payer eligibility solely to make the model train.
2. Add a current Synthea date-based enrollment adapter; validate mappings. Add attrition counts, finer data-quality checks and explicit dataset observation end.
3. Implement clinically reviewed, version-specific well-care measures and licensed value sets where needed. Add infant-specific logic separately.
4. Complete validation-based model selection/calibration, bootstrap intervals and demographic audit. Keep the test set untouched until the protocol is frozen.
5. Obtain an institutional partner, IRB/privacy documentation, funding and CMS approval for TAF. Build a separate secure TAF adapter; public raw-table inputs are not TAF-ready.
6. Validate retrospectively across selected states and years after DQ Atlas review.
7. Pilot clinician-reviewed outreach and evaluate care-gap closure and follow-up. Estimate utilization changes with a credible comparison group; report costs, uncertainty and potential harms.
8. Maintain dated commits, protocols, partner contributions, evaluation results and publications. These document the endeavor's actual progress; code or synthetic accuracy alone does not demonstrate healthcare impact or NIW eligibility.
