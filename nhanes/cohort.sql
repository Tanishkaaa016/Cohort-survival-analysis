-- NHANES 1999-2018 cohort linked to mortality. Rules follow NHANES_PLAN.md.
-- One row per person in each input table, keyed by seqn.

DROP TABLE IF EXISTS flow;
DROP TABLE IF EXISTS cohort;
DROP TABLE IF EXISTS base;

CREATE TABLE base AS
SELECT d.seqn,
       d.cycle,
       MIN(d.ridageyr, 80) AS age,            -- top-coded at 80 or 85 by survey year
       d.ridstatr,
       d.ridexprg,
       m.eligstat,
       m.mortstat,
       m.permth_exm / 12.0 AS years,
       CASE q.diq010 WHEN 1 THEN 1 WHEN 2 THEN 0 WHEN 3 THEN 0 END AS diabetes,  -- borderline = no
       CASE d.riagendr WHEN 1 THEN 1 WHEN 2 THEN 0 END AS male,
       d.ridreth1 AS race,
       CASE WHEN d.dmdeduc2 BETWEEN 1 AND 5 THEN d.dmdeduc2 END AS education,
       CASE WHEN s.smq020 = 2 THEN 'never'
            WHEN s.smq020 = 1 AND s.smq040 IN (1, 2) THEN 'current'
            WHEN s.smq020 = 1 AND s.smq040 = 3 THEN 'former' END AS smoking,
       b.bmxbmi AS bmi,
       (COALESCE(p.bpxsy1, 0) + COALESCE(p.bpxsy2, 0) + COALESCE(p.bpxsy3, 0) + COALESCE(p.bpxsy4, 0))
         / NULLIF((p.bpxsy1 IS NOT NULL) + (p.bpxsy2 IS NOT NULL)
                + (p.bpxsy3 IS NOT NULL) + (p.bpxsy4 IS NOT NULL), 0) AS sbp,
       t.lbxtc AS cholesterol,
       g.lbxgh AS hba1c,
       -- Heart failure, coronary disease, angina, heart attack, stroke.
       CASE WHEN 1 IN (c.mcq160b, c.mcq160c, c.mcq160d, c.mcq160e, c.mcq160f) THEN 1
            WHEN c.mcq160b = 2 AND c.mcq160c = 2 AND c.mcq160d = 2
             AND c.mcq160e = 2 AND c.mcq160f = 2 THEN 0 END AS prior_cvd,
       -- Ten cycles pooled: 1999-2002 uses the four-year weight.
       CASE WHEN d.cycle IN (1999, 2001) THEN d.wtmec4yr * 0.2
            ELSE d.wtmec2yr * 0.1 END AS weight,
       CAST(d.sdmvstra AS INTEGER) AS stratum,
       CAST(d.sdmvpsu AS INTEGER) AS psu
FROM demo d
LEFT JOIN mort m ON m.seqn = d.seqn
LEFT JOIN diq q ON q.seqn = d.seqn
LEFT JOIN smq s ON s.seqn = d.seqn
LEFT JOIN bmx b ON b.seqn = d.seqn
LEFT JOIN bpx p ON p.seqn = d.seqn
LEFT JOIN tchol t ON t.seqn = d.seqn
LEFT JOIN ghb g ON g.seqn = d.seqn
LEFT JOIN mcq c ON c.seqn = d.seqn;

CREATE TABLE cohort AS
SELECT seqn, cycle, years, mortstat AS event, diabetes, age, male, race, education, smoking,
       bmi, sbp, cholesterol, hba1c, prior_cvd, weight, stratum, psu
FROM base
WHERE age >= 20 AND ridstatr = 2 AND eligstat = 1 AND COALESCE(ridexprg, 0) <> 1
  AND diabetes IS NOT NULL AND years > 0 AND weight > 0
  AND education IS NOT NULL AND smoking IS NOT NULL AND bmi IS NOT NULL
  AND sbp IS NOT NULL AND cholesterol IS NOT NULL AND prior_cvd IS NOT NULL;

CREATE TABLE flow AS
SELECT 1 AS step, 'All survey participants' AS criterion, COUNT(*) AS n FROM base
UNION ALL SELECT 2, 'Age 20+', COUNT(*) FROM base WHERE age >= 20
UNION ALL SELECT 3, 'Examined', COUNT(*) FROM base WHERE age >= 20 AND ridstatr = 2
UNION ALL SELECT 4, 'Eligible for mortality follow-up, with follow-up time', COUNT(*) FROM base
    WHERE age >= 20 AND ridstatr = 2 AND eligstat = 1 AND years > 0 AND weight > 0
UNION ALL SELECT 5, 'Not pregnant', COUNT(*) FROM base
    WHERE age >= 20 AND ridstatr = 2 AND eligstat = 1 AND years > 0 AND weight > 0
      AND COALESCE(ridexprg, 0) <> 1
UNION ALL SELECT 6, 'Diabetes status known', COUNT(*) FROM base
    WHERE age >= 20 AND ridstatr = 2 AND eligstat = 1 AND years > 0 AND weight > 0
      AND COALESCE(ridexprg, 0) <> 1 AND diabetes IS NOT NULL
UNION ALL SELECT 7, 'Complete covariates', COUNT(*) FROM cohort;
