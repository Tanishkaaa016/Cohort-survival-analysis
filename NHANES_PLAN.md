# Plan: diabetes and mortality in NHANES

## Question
Do US adults with diabetes die sooner than those without, after adjusting for
other risk factors? Rules below are fixed before any results are seen.

## Data (checked 2026-12-13)
| Source | Files | Size |
|---|---|---|
| NHANES 1999-2018 survey: DEMO, DIQ, BMX, BPX, SMQ, MCQ, BPQ, TCHOL, GHB | 90 | 234 MB |
| Public-use linked mortality, 1999-2018 | 10 | about 5 MB |

- Survey files: `https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/<first year>/DataFiles/<name>.xpt`
  (1999-2004 cholesterol and HbA1c files use older `LAB` names).
- Mortality: https://ftp.cdc.gov/pub/Health_Statistics/NCHS/datalinkage/linked_mortality/
- The files listed there follow people to 2019. CDC's page mentions follow-up to
  2022; confirm which applies to the public files before writing results.

## Terms
Statistical analysis only; no attempts to identify anyone or to link with
identifiable data. https://www.cdc.gov/nchs/policy/data-user-agreement.html
Some follow-up times in the public files are synthetic to protect identities.

## Design
- **Cohort:** adults 20+ who attended the examination and are eligible for
  mortality follow-up. Exclude pregnancy and missing diabetes status.
- **Start of follow-up:** examination date. **Outcome:** death from any cause.
- **Exposure:** self-reported doctor diagnosis of diabetes. Sensitivity analysis:
  also count HbA1c of 6.5% or higher.
- **Covariates:** age, sex, race/ethnicity, education, smoking, BMI, blood
  pressure, cholesterol, prior cardiovascular disease.
- **Missing data:** report counts; main analysis uses complete cases.

## Analysis
- SQL builds the cohort and an attrition table, as in the Synthea pipeline.
- Survey weights (check against CDC guidance): WTMEC4YR x 4/20 for 1999-2002,
  WTMEC2YR x 1/10 for each later cycle.
- Design variables: strata SDMVSTRA, clusters SDMVPSU.
- Weighted Kaplan-Meier curves and Cox regression, with assumption checks.
- lifelines handles weights and clustered errors but not the full survey design.
  Check the Cox result with R's `survey` package (`svycoxph`).

## Steps
1. Download and load the files.
2. Harmonize variable names across cycles.
3. Build the cohort in SQL, with tests.
4. Analyze, then check death counts and risk factors against published figures.
5. Update the README and resume line with whatever the result is.

## What changed while building (2026-12-13)
- R was not installed, so design-based errors were computed in Python and tested
  against refitting with perturbed weights, not against `svycoxph`.
- lifelines' assumption test ignores survey design, so proportional hazards for
  diabetes was checked by estimating it within follow-up periods.
- Follow-up in the public files ends in 2019 (longest follow-up 20.8 years).
