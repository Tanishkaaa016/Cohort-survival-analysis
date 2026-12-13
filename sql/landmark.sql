-- Age-50 landmark cohort: everyone is compared from their 50th birthday.
-- Added after the hypertension-onset design proved uninformative (see README).

DROP TABLE IF EXISTS landmark_flow;
DROP TABLE IF EXISTS landmark_cohort;
DROP TABLE IF EXISTS landmark_candidates;

CREATE TEMP TABLE landmark_candidates AS
SELECT p.id AS patient,
       date(p.birthdate, '+50 years') AS index_date,
       CASE WHEN p.gender = 'M' THEN 1 ELSE 0 END AS male,
       date(NULLIF(p.deathdate, '')) AS death_date,
       MIN(date(e.start)) AS first_encounter,
       MAX(date(e.start)) AS last_encounter
FROM patients p
JOIN encounters e ON e.patient = p.id
GROUP BY p.id;

CREATE TABLE landmark_flow AS
SELECT 1 AS step, 'Has any encounter' AS criterion, COUNT(*) AS n FROM landmark_candidates
UNION ALL
SELECT 2, '365+ days of history before age 50', COUNT(*) FROM landmark_candidates
WHERE julianday(index_date) - julianday(first_encounter) >= 365
UNION ALL
SELECT 3, 'Alive and followed past age 50', COUNT(*) FROM landmark_candidates
WHERE julianday(index_date) - julianday(first_encounter) >= 365
  AND COALESCE(death_date, last_encounter) > index_date;

CREATE TABLE landmark_cohort AS
SELECT c.patient,
       c.index_date,
       c.male,
       EXISTS (SELECT 1 FROM conditions x WHERE x.patient = c.patient
               AND x.code = '44054006' AND date(x.start) <= c.index_date) AS diabetes,
       EXISTS (SELECT 1 FROM conditions x WHERE x.patient = c.patient
               AND x.code = '59621000' AND date(x.start) <= c.index_date) AS hypertension,
       EXISTS (SELECT 1 FROM conditions x WHERE x.patient = c.patient
               AND x.code IN ('22298006', '401303003', '401314000',   -- heart attack
                              '53741008', '414545008',                -- coronary / ischemic heart disease
                              '230690007',                            -- stroke
                              '88805009', '84114007')                 -- heart failure
               AND date(x.start) <= c.index_date) AS prior_cvd,
       CASE WHEN c.death_date IS NOT NULL THEN 1 ELSE 0 END AS event,
       (julianday(COALESCE(c.death_date, c.last_encounter))
          - julianday(c.index_date)) / 365.25 AS years
FROM landmark_candidates c
WHERE julianday(c.index_date) - julianday(c.first_encounter) >= 365
  AND COALESCE(c.death_date, c.last_encounter) > c.index_date;
