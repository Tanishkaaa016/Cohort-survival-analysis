# Diabetes and all-cause mortality: cohort and time-to-event analysis

SQL (SQLite) builds the cohorts. Python (lifelines) fits Kaplan-Meier curves and
Cox regression.

**Do US adults with diabetes die sooner?** In 44,853 adults from NHANES
1999-2018, followed to the end of 2019 (6,734 deaths), diabetes was associated with a
**52% higher rate of death** after adjustment (hazard ratio 1.52, 95% CI 1.40-1.65).

![Weighted survival curves by diabetes status](results/nhanes/kaplan_meier.png)

| Model | Diabetes hazard ratio | 95% CI |
|---|---|---|
| Unadjusted | 3.60 | 3.35-3.86 |
| Age, sex, race/ethnicity | 1.72 | 1.60-1.85 |
| **Full** (+ education, smoking, BMI, systolic BP, cholesterol, prior CVD) | **1.52** | **1.40-1.65** |
| Full, HbA1c 6.5%+ also counted as diabetes | 1.48 | 1.37-1.60 |
| Full, stratified by age band and sex | 1.61 | 1.49-1.75 |
| Full, years 0-5 of follow-up | 1.49 | 1.31-1.70 |
| Full, years 5-10 | 1.45 | 1.30-1.61 |
| Full, years 10+ | 1.68 | 1.42-1.99 |

The curves are unadjusted, so much of their gap reflects age.

## Method
- **Cohort:** examined adults 20+, not pregnant, eligible for mortality follow-up,
  with complete data (44,853 of 50,774 with known diabetes status).
- **Follow-up:** from examination to death or end of 2019.
- **Survey design:** pooled examination weights; Taylor-linearized standard errors
  using strata and clusters (`nhanes/survey_cox.py`), tested against refitting
  with perturbed weights. Not cross-checked against R's `survey` package.
- Rules were written down before results (`NHANES_PLAN.md`).

## Sanity checks
- Diagnosed diabetes in 2013-2016: 10.7% here (weighted, crude);
  [CDC reports 10.5%](https://www.cdc.gov/nchs/products/databriefs/db319.htm).
- A [meta-analysis of 97 studies](https://pubmed.ncbi.nlm.nih.gov/21366474/)
  found HR 1.80, adjusting for age, sex, smoking and BMI only.

## Limitations
- Observational: this is an association, not proof that diabetes causes the gap.
- Diabetes and most history are self-reported and measured once.
- About 12% were dropped for missing data, with no imputation.
- Age is top-coded at 80. No adjustment for medications, kidney function or activity.
- Proportional hazards was checked for diabetes only (the period rows above).
- Public mortality files contain some synthetic follow-up times.

## Running the NHANES analysis
Downloading the data means accepting the
[CDC data use agreement](https://www.cdc.gov/nchs/policy/data-user-agreement.html).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python nhanes/download.py
.venv/bin/python nhanes/build.py
.venv/bin/python nhanes/analyze.py
.venv/bin/python -m unittest discover -s tests
```

---

## Earlier stage: pipeline development on synthetic records

The pipeline was first built on simulated Synthea patients. **These results
describe the simulator, not real people.**

### Question
Do people with diabetes die sooner than people without it?

### Results (11,474 generated patients, Synthea 3.4.0)
No clear difference by diabetes status in either design.

| Design | Patients (diabetes) | Deaths (diabetes) | Adjusted HR for diabetes | 95% CI |
|---|---|---|---|---|
| From 50th birthday | 4,655 (389) | 973 (89) | 1.11 | 0.89-1.39 |
| Same, stratified by hypertension | | | 1.10 | 0.88-1.38 |
| From hypertension diagnosis | 2,637 (347) | 562 (74) | 0.93 | 0.73-1.20 |
| Same, stratified by age band | | | 0.97 | 0.75-1.25 |

Log-rank p = 0.12 (age 50) and 0.21 (diagnosis). The intervals still allow a
moderate effect in either direction, so this is not proof of no effect.

### Designs
- **From 50th birthday:** at least 365 days of earlier records, alive and followed
  after age 50. Covariates: sex, hypertension, prior cardiovascular disease.
- **From hypertension diagnosis:** adults with 365 days of earlier records and
  some follow-up. Covariates: age, sex, prior cardiovascular disease.
- Exposure and covariates use only records dated on or before the start date.
- Outcome is death from any cause; survivors are censored at their last encounter.
- Where a covariate failed the proportional-hazards test, a stratified model is
  also reported.

### How the analysis changed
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

### Limitations
- No smoking, BMI, blood pressure or medication covariates.
- Diabetes diagnosed after the start date counts as unexposed.
- Survivors' follow-up ends at their last encounter.

### Running the Synthea analysis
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
