-- What share of complaints was answered on time, month by month?
-- Complaints that are still "In progress" have no final answer and are left out.
SELECT month,
       COUNT(*)              AS answered,
       SUM(timely = 'No')    AS late,
       ROUND(100.0 * SUM(timely = 'Yes') / COUNT(*), 2) AS timely_pct
FROM v_complaints
WHERE theme <> 'Other'
  AND company_response <> 'In progress'
GROUP BY month
ORDER BY month;
