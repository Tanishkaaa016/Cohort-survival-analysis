# Cohort and time-to-event analysis on synthetic patient records

SQL (SQLite) builds patient cohorts and outcomes from Synthea records. Python
(lifelines) fits Kaplan-Meier curves and Cox regression.

**The data are simulated.** Results describe the Synthea simulator, not real patients.

## Question
Do people with diabetes die sooner than people without it?

## Results (11,474 generated patients, Synthea 3.4.0)
No clear difference by diabetes status in either design.

| Design | Patients (diabetes) | Deaths (diabetes) | Adjusted HR for diabetes | 95% CI |
|---|---|---|---|---|
| From 50th birthday | 4,655 (389) | 973 (89) | 1.11 | 0.89-1.39 |
| Same, stratified by hypertension | | | 1.10 | 0.88-1.38 |
| From hypertension diagnosis | 2,637 (347) | 562 (74) | 0.93 | 0.73-1.20 |
| Same, stratified by age band | | | 0.97 | 0.75-1.25 |

Log-rank p = 0.12 (age 50) and 0.21 (diagnosis). The intervals still allow a
moderate effect in either direction, so this is not proof of no effect.

## Designs
- **From 50th birthday:** at least 365 days of earlier records, alive and followed
  after age 50. Covariates: sex, hypertension, prior cardiovascular disease.
- **From hypertension diagnosis:** adults with 365 days of earlier records and
  some follow-up. Covariates: age, sex, prior cardiovascular disease.
- Exposure and covariates use only records dated on or before the start date.
- Outcome is death from any cause; survivors are censored at their last encounter.
- Where a covariate failed the proportional-hazards test, a stratified model is
  also reported.

## How the analysis changed
1. The first run used a 1,163-patient sample file (2021). It dated 165 of 197
   hypertension diagnoses at age 18, so diabetes was tangled with diagnosis age.
2. The age-50 design was added after seeing that.
3. A larger population was generated with a newer Synthea version.
4. That version uses other codes for heart disease and heart failure. They were
   added to the prior-CVD list after a first look at the new results. The diabetes
   hazard ratios moved by less than 0.02.

Because of these changes, treat the analysis as exploratory.
Sample-file results are in `results/` (age-50 diabetes HR 0.89, CI 0.47-1.69);
larger-population results are in `results/synthea10k/`.

## Limitations
- No smoking, BMI, blood pressure or medication covariates.
- Diabetes diagnosed after the start date counts as unexposed.
- Survivors' follow-up ends at their last encounter.

## Run it
Needs Java 11+ and `synthea-with-dependencies.jar` from
https://github.com/synthetichealth/synthea/releases/tag/v3.4.0 saved in `tools/`.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
java -Xmx4g -jar tools/synthea-with-dependencies.jar -s 2026 -cs 2026 -r 20261201 -e 20261201 -p 10000 --exporter.years_of_history=0 --exporter.csv.export=true --exporter.csv.included_files=patients.csv,conditions.csv,encounters.csv --exporter.fhir.export=false --exporter.hospital.fhir.export=false --exporter.practitioner.fhir.export=false --exporter.baseDirectory=data/synthea10k/output
.venv/bin/python src/build_cohort.py data/synthea10k/output/csv --db data/synthea10k.db
.venv/bin/python src/analyze.py --db data/synthea10k.db --out results/synthea10k
.venv/bin/python -m unittest discover -s tests
```
