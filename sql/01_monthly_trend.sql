-- How many complaints arrive per month in each risk theme?
SELECT month,
       SUM(theme = 'Fraud')          AS fraud,
       SUM(theme = 'Payment errors') AS payment_errors,
       SUM(theme = 'Access problems') AS access_problems,
       SUM(theme = 'Other')          AS other,
       COUNT(*)                      AS total
FROM v_complaints
GROUP BY month
ORDER BY month;
