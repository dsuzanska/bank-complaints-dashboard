-- How did each theme change against the same months of the year before?
-- Only January to November is compared, because the data ends in November 2026.
WITH yearly AS (
    SELECT theme,
           CAST(substr(date_received, 1, 4) AS INTEGER) AS year,
           COUNT(*) AS complaints
    FROM v_complaints
    WHERE substr(date_received, 6, 2) <= '11'
    GROUP BY theme, year
)
SELECT now.theme,
       now.year,
       now.complaints,
       before.complaints AS year_before,
       ROUND(100.0 * (now.complaints - before.complaints) / before.complaints, 1)
           AS change_pct
FROM yearly AS now
JOIN yearly AS before
  ON before.theme = now.theme
 AND before.year = now.year - 1
ORDER BY now.theme, now.year;
