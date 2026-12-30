-- Which problems are reported most often within the three risk themes?
SELECT theme,
       issue,
       sub_issue,
       COUNT(*) AS complaints,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_pct
FROM v_complaints
WHERE theme <> 'Other'
GROUP BY theme, issue, sub_issue
ORDER BY complaints DESC
LIMIT 15;
