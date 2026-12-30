-- Three tables and one view. The database is rebuilt on every load.
DROP VIEW IF EXISTS v_complaints;
DROP TABLE IF EXISTS complaints;
DROP TABLE IF EXISTS issue_map;
DROP TABLE IF EXISTS skipped_rows;

CREATE TABLE complaints (
    complaint_id     INTEGER PRIMARY KEY,
    date_received    TEXT NOT NULL,      -- YYYY-MM-DD
    date_sent        TEXT,
    product          TEXT NOT NULL,
    sub_product      TEXT,
    issue            TEXT,
    sub_issue        TEXT,
    company          TEXT NOT NULL,
    state            TEXT,
    submitted_via    TEXT,
    company_response TEXT,
    timely           TEXT                -- Yes / No
);

-- Own grouping of CFPB issues into risk themes (data/issue_map.csv).
-- Empty sub_issue: the CFPB form has no sub-issues for this issue.
CREATE TABLE issue_map (
    issue     TEXT NOT NULL,
    sub_issue TEXT NOT NULL,
    theme     TEXT NOT NULL,
    PRIMARY KEY (issue, sub_issue)
);

-- Rows that were left out while loading, with the reason
CREATE TABLE skipped_rows (
    file         TEXT NOT NULL,
    line         INTEGER NOT NULL,
    complaint_id TEXT,
    kind         TEXT NOT NULL,          -- rejected / duplicates
    reason       TEXT NOT NULL
);

CREATE VIEW v_complaints AS
SELECT c.*,
       substr(c.date_received, 1, 7)      AS month,
       COALESCE(m.theme, 'Other') AS theme
FROM complaints c
LEFT JOIN issue_map m
       ON m.issue = c.issue
      AND m.sub_issue = COALESCE(c.sub_issue, '');
