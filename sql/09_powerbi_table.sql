-- Table for Power BI: one row per month, theme, problem, product and company.
-- Companies with fewer than 1,000 risk complaints become "All other companies".
WITH big_companies AS (
    SELECT company
    FROM v_complaints
    WHERE theme <> 'Other'
    GROUP BY company
    HAVING COUNT(*) >= 1000
)
SELECT v.month || '-01'                         AS month,
       v.theme                                  AS theme,
       COALESCE(v.sub_issue, v.issue)           AS problem,
       v.product                                AS product,
       COALESCE(b.company, 'All other companies') AS company,
       COUNT(*)                                 AS complaints,
       SUM(v.company_response <> 'In progress') AS answered,
       SUM(v.company_response <> 'In progress' AND v.timely = 'Yes') AS on_time
FROM v_complaints v
LEFT JOIN big_companies b ON b.company = v.company
WHERE v.theme <> 'Other'
GROUP BY 1, 2, 3, 4, 5
ORDER BY 1, 2, 3, 4, 5;
