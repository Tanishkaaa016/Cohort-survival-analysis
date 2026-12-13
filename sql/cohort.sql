-- Hypertension cohort: one row per eligible patient.
-- Input tables: patients, conditions, encounters (Synthea CSV columns).
-- Index date = first essential hypertension diagnosis (SNOMED 59621000).

DROP TABLE IF EXISTS cohort_flow;
DROP TABLE IF EXISTS analysis_cohort;
DROP TABLE IF EXISTS candidates;

CREATE TEMP TABLE candidates AS
WITH dx AS (
    SELECT patient, MIN(date(start)) AS index_date
    FROM conditions
    WHERE code = '59621000'
    GROUP BY patient
),
activity AS (
    SELECT patient,
           MIN(date(start)) AS first_encounter,
           MAX(date(start)) AS last_encounter
    FROM encounters
    GROUP BY patient
)
SELECT p.id AS patient,
       dx.index_date,
       (julianday(dx.index_date) - julianday(p.birthdate)) / 365.25 AS age,
       CASE WHEN p.gender = 'M' THEN 1 ELSE 0 END AS male,
       date(NULLIF(p.deathdate, '')) AS death_date,
       a.first_encounter,
       a.last_encounter
FROM dx
JOIN patients p ON p.id = dx.patient
JOIN activity a ON a.patient = dx.patient;

-- Attrition counts, applied in order.
CREATE TABLE cohort_flow AS
SELECT 1 AS step, 'Any hypertension diagnosis' AS criterion, COUNT(*) AS n FROM candidates
UNION ALL
SELECT 2, 'Age 18+ at diagnosis', COUNT(*) FROM candidates WHERE age >= 18
UNION ALL
SELECT 3, '365+ days of prior history', COUNT(*) FROM candidates
WHERE age >= 18 AND julianday(index_date) - julianday(first_encounter) >= 365
UNION ALL
SELECT 4, 'Follow-up after diagnosis', COUNT(*) FROM candidates
WHERE age >= 18 AND julianday(index_date) - julianday(first_encounter) >= 365
  AND COALESCE(death_date, last_encounter) > index_date;

-- Outcome: all-cause death. Survivors are censored at their last encounter.
-- Covariates use only records dated on or before the index date.
CREATE TABLE analysis_cohort AS
SELECT c.patient,
       c.index_date,
       c.age,
       c.male,
       EXISTS (SELECT 1 FROM conditions x WHERE x.patient = c.patient
               AND x.code = '44054006' AND date(x.start) <= c.index_date) AS diabetes,
       EXISTS (SELECT 1 FROM conditions x WHERE x.patient = c.patient
               AND x.code IN ('22298006', '401303003', '401314000',   -- heart attack
                              '53741008', '414545008',                -- coronary / ischemic heart disease
                              '230690007',                            -- stroke
                              '88805009', '84114007')                 -- heart failure
               AND date(x.start) <= c.index_date) AS prior_cvd,
       CASE WHEN c.death_date IS NOT NULL THEN 1 ELSE 0 END AS event,
       (julianday(COALESCE(c.death_date, c.last_encounter))
          - julianday(c.index_date)) / 365.25 AS years
FROM candidates c
WHERE c.age >= 18
  AND julianday(c.index_date) - julianday(c.first_encounter) >= 365
  AND COALESCE(c.death_date, c.last_encounter) > c.index_date;
