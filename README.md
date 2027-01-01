# Bank Complaints Analysis

What do customers of US banks and payment companies complain about, and do they get an
answer on time? This project loads public complaints from the US regulator CFPB into a
database, answers eight questions with SQL and shows the main results in a one-page Power BI
report.

![Power BI report: complaints per month and the ten most common problems](powerbi/report_page_1.png)

*Screenshot of the Power BI report. The file is [powerbi/complaints_report.pbix](powerbi/complaints_report.pbix).*

## Data

- **Source:** [CFPB Consumer Complaint Database](https://www.consumerfinance.gov/data-research/consumer-complaints/), read through its public API
- **Part used:** accounts, credit cards, prepaid cards and money transfers, January 2024 to November 2026
- **Size:** 641,731 complaints. 310,189 of them concern the three themes below

The CFPB sorts complaints by issue and sub-issue. `data/issue_map.csv` groups them into
themes that are close to non-financial risk:

| Theme | Examples | Complaints |
|---|---|---|
| Payment errors | deposits and withdrawals, banking errors, other transaction problems ([why](#why-other-transaction-problem-counts-as-a-payment-error)) | 167,355 |
| Fraud | scams, unauthorised transactions, accounts opened without consent | 111,228 |
| Access problems | no access to an account or mobile wallet, card does not work | 31,606 |

## What the data shows

- **Fraud complaints are growing.** From January to November 2026 there were 44,528,
  20% more than in the same months of 2025.
- **98.7% of answered complaints were answered on time.** Companies with fewer than 1,000
  complaints reach only 94.0%.
- **January 2025 is an outlier.** Payment errors jumped to 50,570, against 2,683 in the month before.
  Query 07 shows which companies were behind it:
  - *Capital One:* 3,812 of 4,530 complaints arrived on 17 and 18 January, during a
    [technical outage at a service provider](https://www.bankingdive.com/news/capital-one-outage-fis-bank-of-oklahoma-citi/737847/).
  - *Block (Cash App):* 27,929 complaints. They peaked on 17 January, the day after the CFPB
    [ordered the company to refund customers](https://www.consumerfinance.gov/enforcement/actions/block-inc/).
    The timing suggests a reaction to the news, not a technical failure.
  - *Early Warning Services (Zelle):* 14,405 complaints. In the same month,
    [videos on TikTok wrongly promised money](https://www.consumerreports.org/money/scams-fraud/cfpb-not-giving-money-to-people-scammed-on-zelle-cash-app-a9372236265/)
    to anyone who complained to the CFPB about Zelle.

  A jump in complaints is a reason to look closer, not proof of an incident.

### Why "Other transaction problem" counts as a payment error

This CFPB issue is the largest and the most debatable part of the theme: 62,709 complaints,
37% of all payment errors. Two thirds of them (42,521) arrived in January 2025.

**Reasons for the choice**

- The [CFPB complaint form](https://files.consumerfinance.gov/f/documents/cfpb_consumer-complaint-form-product-issue-options_2026.pdf)
  describes it as "unauthorized transaction, cancellation, refund". It is offered only for
  money transfers and virtual currency, and it concerns a transaction, not fees or service.
- The form offers "Fraud or scam" as a separate choice for the same products. Customers who
  saw their case mainly as fraud could choose that instead.

**What speaks against it**

- The issue is mixed. Unauthorised transactions belong to fraud, and the data has no sub-issue
  to separate them. The number of payment errors is therefore an upper estimate.
- Of the January 2025 complaints, 41,818 concern Block (Cash App) and Early Warning Services
  (Zelle). Consumer Reports found that [videos on TikTok wrongly promised money](https://www.consumerreports.org/money/scams-fraud/cfpb-not-giving-money-to-people-scammed-on-zelle-cash-app-a9372236265/)
  to anyone who complained to the CFPB about Zelle. The peak therefore does not show that many
  payments failed in that month.

**How much the choice matters**

| | With this issue | Without it |
|---|---|---|
| Payment errors in total | 167,355 | 104,646 |
| Payment errors in January 2025 | 50,570 | 8,049 |
| Change January to November, 2025 to 2026 | -47.7% | +15.6% |
| Answered on time, all three themes | 98.7% | 98.6% |

The trend depends on this choice: the apparent fall in 2026 comes from the January 2025 peak.
Without this issue, payment errors keep growing. To test another grouping, change the line in
`data/issue_map.csv` and run `load.py` and `export.py` again.

## Queries

| File | Question | SQL used |
|---|---|---|
| `01_monthly_trend` | How many complaints arrive per month in each theme? | `GROUP BY`, conditional `SUM` |
| `02_top_problems` | Which problems are reported most often? | share with a window function |
| `03_year_over_year` | How did each theme change against the year before? | CTE, self join |
| `04_timely_by_month` | What share was answered on time each month? | filtered share |
| `05_timely_by_company` | Which companies answer late most often? | `HAVING` |
| `06_outcome_by_theme` | How often does the customer get money back? | several shares in one query |
| `07_unusual_months` | When did a company get far more complaints than usual? | moving average with `WINDOW` |
| `08_data_quality` | Can the numbers be trusted? | `UNION ALL`, `NOT EXISTS` |

The queries are in `sql/`, their results in `results/`.

## Run it

You need Python 3 and `curl`, which macOS already has.

**1. Set up**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

**2. Try it with the example files, no download**

```bash
python load.py --folder data/sample --db data/sample.db
python export.py --db data/sample.db --out sample_output
```

`data/sample/` holds two small files in the CFPB format. All companies and complaints in them
are invented, and some rows are wrong on purpose. The first command should print:

```
34 rows read, 24 stored, 2 duplicates, 8 rejected
```

Queries 03, 05 and 07 return no rows here. They need more than one year of data or companies
with at least 1,000 complaints.

**3. Run it with the real data**

```bash
python load.py      # about 20 minutes, because the API limits exports
python export.py    # runs the queries and writes the Power BI table
```

An interrupted download continues with the first missing month. For another period, use
`python load.py --start 2025-01 --end 2025-06`. To download a month again, delete its file in
`data/raw/`. One query on its own:
`sqlite3 -header -column data/complaints.db < sql/04_timely_by_month.sql`

The downloaded files and the database (about 340 MB) are not part of the repository.

**4. Open the report**

`powerbi/complaints_report.pbix` opens in Power BI Desktop, which runs on Windows only. The data
is already inside the file. To refresh it, set the path to your copy of `complaints_powerbi.xlsx`
under *Transform data > Data source settings*. The measures, visuals and check values are in
[powerbi/REPORT.md](powerbi/REPORT.md).

## How the data is checked

Every row is checked before it reaches the database. Wrong values are not guessed or repaired.

| Problem | What happens |
|---|---|
| Complaint ID, date received, product, company or company response missing | row rejected |
| Date that does not exist, has another format, is in the future or before December 2011 | row rejected |
| Complaint sent to the company before it was received | row rejected |
| Timely response is not Yes or No, or the row has too few or too many values | row rejected |
| Same complaint ID twice | first row kept, second one skipped |
| Issue, sub-issue or state missing | row kept, because the CFPB leaves these empty in valid complaints |
| File is empty, not UTF-8 or has other columns | loading stops with a message, the old database stays |

Skipped rows are listed in the table `skipped_rows` with file, line and reason. Rows read must
equal rows stored, skipped and rejected, otherwise the old database is kept. In the full
download of 29 December 2026, no row was rejected and none was a duplicate.

## Limits

- Complaints are what customers report. They are not confirmed incidents, and large
  companies naturally receive more of them.
- The CFPB has no category for outages. "Access problems" is the closest match.
- Some CFPB categories are mixed. "Problem using a debit or ATM card" covers unauthorised use,
  fees and disputes, so no theme clearly fits and it is not counted in any.
- 6,499 complaints were still in progress on 29 December 2026, mostly from November. The
  on-time share for November can still change.
- The CFPB updates the database regularly, so a new download gives slightly different numbers.

## Summary

The project collects publicly available complaints about US banks and payment services through the Consumer Financial Protection Bureau (CFPB) API and stores them in a SQLite database. Eight SQL queries analyse complaint trends, issue categories and the share of complaints receiving timely responses. Topics such as fraud, payment errors and access issues are relevant to non-financial risk management.

### AI-Assisted Development

AI tools were used to support code implementation, debugging and documentation. All AI-generated outputs were reviewed and validated by the developer.

| Area | AI Contribution | Developer Responsibility |
|---|---|---|
| Architecture & Implementation | Code suggestions, project structure and debugging. | Design decisions and understanding of implemented logic. |
| Data & SQL | Assistance with data processing, SQL queries and KPI formulas. | Data quality rules, query validation and metric definitions. |
| Analysis & Visualisation | Analytical hypotheses and dashboard suggestions. | Interpretation of results and justification of visual choices. |
| Testing & Documentation | Test case suggestions and documentation drafts. | Verification of correctness and factual accuracy. |

**Principle:** AI-assisted implementation, independently validated results.
