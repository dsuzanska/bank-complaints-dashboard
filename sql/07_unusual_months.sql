-- In which months did a company get far more complaints than usual?
-- "Usual" is the average of the three months before. A jump can point to an
-- outage or a fraud wave, but it does not prove one.
WITH calendar AS (
    SELECT DISTINCT month FROM v_complaints
),
big_companies AS (
    SELECT company
    FROM v_complaints
    WHERE theme <> 'Other'
    GROUP BY company
    HAVING COUNT(*) >= 1000
),
monthly AS (          -- months without complaints count as 0
    SELECT b.company, k.month, t.theme, COUNT(v.complaint_id) AS complaints
    FROM big_companies b
    CROSS JOIN calendar k
    CROSS JOIN (SELECT DISTINCT theme FROM issue_map) t
    LEFT JOIN v_complaints v
           ON v.company = b.company AND v.month = k.month AND v.theme = t.theme
    GROUP BY b.company, k.month, t.theme
),
compared AS (
    SELECT *,
           AVG(complaints) OVER last_three AS usual,
           COUNT(*)        OVER last_three AS months_before
    FROM monthly
    WINDOW last_three AS (PARTITION BY company, theme ORDER BY month
                          ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING)
)
SELECT company, theme, month, complaints,
       ROUND(usual, 1)              AS usual,
       ROUND(complaints / usual, 1) AS times_usual
FROM compared
WHERE months_before = 3
  AND complaints >= 100
  AND complaints >= 2 * usual
ORDER BY times_usual DESC
LIMIT 20;
