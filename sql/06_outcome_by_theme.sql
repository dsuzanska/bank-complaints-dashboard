-- How often does the consumer get money back, by theme?
SELECT theme,
       COUNT(*) AS answered,
       ROUND(100.0 * SUM(company_response = 'Closed with monetary relief')
             / COUNT(*), 1) AS money_back_pct,
       ROUND(100.0 * SUM(company_response = 'Closed with non-monetary relief')
             / COUNT(*), 1) AS other_relief_pct,
       ROUND(100.0 * SUM(company_response = 'Closed with explanation')
             / COUNT(*), 1) AS explanation_only_pct
FROM v_complaints
WHERE company_response <> 'In progress'
GROUP BY theme
ORDER BY money_back_pct DESC;
