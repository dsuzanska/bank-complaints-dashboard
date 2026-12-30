-- Can the numbers be trusted? Every check returns the number of rows affected.
SELECT 'rows in total' AS check_name, COUNT(*) AS row_count FROM complaints
UNION ALL
SELECT 'rejected while loading', COUNT(*) FROM skipped_rows WHERE kind = 'rejected'
UNION ALL
SELECT 'duplicates skipped', COUNT(*) FROM skipped_rows WHERE kind = 'duplicates'
UNION ALL
SELECT 'no issue given', COUNT(*) FROM complaints WHERE issue IS NULL
UNION ALL
SELECT 'no state given', COUNT(*) FROM complaints WHERE state IS NULL
UNION ALL
SELECT 'still in progress', COUNT(*) FROM complaints
WHERE company_response = 'In progress'
UNION ALL
SELECT 'in issue_map but never in the data', COUNT(*) FROM issue_map m
WHERE NOT EXISTS (SELECT 1 FROM complaints c
                  WHERE c.issue = m.issue
                    AND COALESCE(c.sub_issue, '') = m.sub_issue);
