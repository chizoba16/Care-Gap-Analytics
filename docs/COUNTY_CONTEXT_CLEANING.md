# Lab 06 — ACS and AHRF county context

## Scope and sources

Use the previously acquired Census 2020–2024 ACS five-year detailed tables and HRSA 2024–2025 AHRF county release. The exact extract and technical guide hashes match the acquisition report. See [source access](CONTEXT_DATA_FOUNDATION.md). The observation unit is county or county-equivalent, not an individual or Medicaid beneficiary. AHRF fields have different observation years, not a single 2025 snapshot. Virginia independent cities are retained as county-equivalents.

## Step 1: profile and validate keys

```python
import pandas as pd
a = pd.read_csv('data/processed/acs_2020_2024_five_states.csv', dtype=str, keep_default_na=False)
h = pd.read_csv('data/processed/ahrf_2024_2025_five_states.csv', dtype=str, keep_default_na=False)
print(a.shape, h.shape)
print(a.groupby('state').size())
```

Both inputs have 307 records (ACS 15 fields, AHRF 4,352 fields). Use string five-digit county FIPS, check uniqueness, validate state prefix and AHRF state+county components, and match one-to-one. All 307 join, with zero unmatched keys and zero duplicates. Counts: NY 62, NJ 21, MD 24, VA 133, PA 67.

## Step 2: ACS estimates and uncertainty

| Table | Meaning and denominator |
|---|---|
| B01003 | Total resident population |
| B17001 | People for whom poverty status is determined; below-poverty numerator |
| B19013 | Median household income, 2024 inflation-adjusted dollars |
| B08201 | Households; no-vehicle numerator |

Preserve every published estimate and numeric margin of error (MOE) as nullable integers. All 307 population MOEs use `-555555555` (controlled estimate); set numeric MOE to null with status `controlled`, not zero or negative. Other fields are complete. [Census data notes](https://www.census.gov/data/developers/data-sets/acs-1year/data-notes.html) explain the sentinel. Reject unexpected numeric tokens; do not fabricate values. Calculate poverty percentage and no-vehicle percentage using each table's own denominator, not total population. Validate numerators do not exceed denominators. Derived 90% MOEs use Census approximate subset-proportion formula `100*sqrt(MOE_A² - p²*MOE_B²)/B`, plus instead of minus if the radicand is negative, and `100*MOE_A/B` if p=1. Zero denominators or missing inputs yield null; these are approximate MOEs, not precision guarantees. [Census statistical testing instructions](https://www2.census.gov/programs-surveys/acs/tech_docs/statistical_testing/2025_Instructions_for_Stat_Testing_ACS.pdf).

## Step 3: AHRF field selection and restrictions

Consult the official technical workbook and user guide within `AHRF_USER_TECH_2024-2025.zip`. Select eight government-source fields only; do not blindly type all 4,352 variables or use licensed AMA/AHA/ADA data. AHRF's guide restricts reproduction for reuse/resale and copying third-party data without consent. Keep AHRF-derived county data and joined output local for research; do not upload them to a public repository or distribute in a deliverable. Request permission before wider reuse or obtain equivalent indicators from independently licensed official sources. The private tables are reproducible from the original authorized source. No restricted source values are included in the audit report.

| Source fields | Definition |
|---|---|
| `hpsa_prim_care_25`, `hpsa_dent_25`, `hpsa_mentl_hlth_25` | HRSA Feb 2025 county shortage designations: 0 none, 1 whole county, 2 part county; not counts or ordinal severity scores |
| `rural_urban_contnm_23` | USDA 2023 Rural-Urban Continuum Code 1–9; categorical classification |
| `nhsc_sites_24`, `nhsc_prim_care_sites_24`, `nhsc_dent_sites_24`, `nhsc_mentl_hlth_sites_24` | HRSA 2024 National Health Service Corps sites with providers (total and discipline categories); not all clinics or physician counts; categories can overlap |

No missing selected fields observed; preserve zeros as reported and unknown values as null. Do not infer access, Medicaid participation or provider capacity from NHSC site counts alone.

## Step 4: output, validation and exercises

```bash
python -m pip install -r requirements.txt
python clean_county_context.py
python -m unittest discover -s tests -v
```

`data/silver/acs_county_clean.{csv,parquet}` contains 307 rows and 20 fields. `ahrf_county_selected_private.{csv,parquet}` contains 307 rows and 15 fields. `county_context_joined_private.{csv,parquet}` contains 307 rows and 33 fields. All Parquet round trips passed complete equality checks. [Audit](../reports/county_context_cleaning.json) records hashes and mappings. Only ACS output, documentation, and audit are packaged for download; rebuild local HRSA tables with the code and original release.

```sql
SELECT state, county_fips, poverty_pct, poverty_pct_moe, no_vehicle_pct
FROM read_parquet('data/silver/acs_county_clean.parquet')
ORDER BY poverty_pct DESC;
```

Exercises: compare proportions with MOEs; explain why averaging county percentages is not a statewide estimate; intentionally duplicate a FIPS and observe the validation failure; compare rural categories with contextual indicators in the private joined table. No county poverty or transport measure establishes an individual's care gap; temporal reference periods differ, and HPSA status is not a Medicaid-specific measure. No patient linkage or model training. Next: Gold analytical data model with grain-aware joins, permissions and explicit measure definitions.
