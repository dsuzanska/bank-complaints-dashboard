-- Which companies answer late most often?
-- Companies with fewer than 1,000 answered complaints are left out,
-- because a few late answers would move their share too much.
SELECT company,
       COUNT(*)           AS answered,
       SUM(timely = 'No') AS late,
       ROUND(100.0 * SUM(timely = 'Yes') / COUNT(*), 2) AS timely_pct
FROM v_complaints
WHERE theme <> 'Other'
  AND company_response <> 'In progress'
GROUP BY company
HAVING COUNT(*) >= 1000
ORDER BY timely_pct, late DESC
LIMIT 15;
