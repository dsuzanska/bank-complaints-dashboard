# Power BI report

Page 1 is built and saved in `complaints_report.pbix`. Page 2 is planned: its image is a layout
drawn in Python, not a screenshot.

Data: `complaints_powerbi.xlsx`, table `Complaints`. One row stands for one month, theme,
problem, product and company, so counts are always added up, never counted by row.

| Column | Meaning |
|---|---|
| month | first day of the month in which the CFPB received the complaint |
| theme, problem, product | what the complaint is about |
| company | companies with fewer than 1,000 complaints are "All other companies" |
| complaints | number of complaints |
| answered | complaints that are no longer in progress |
| on_time | answered complaints with a timely response |

When the file is loaded, `month` arrives as a number (45292 is 1 January 2024). Its type is set to
Date in Power Query, otherwise the line chart has no months.

## Measures

```
Total complaints = SUM(Complaints[complaints])
Answered complaints = SUM(Complaints[answered])
Late answers = SUM(Complaints[answered]) - SUM(Complaints[on_time])
On-time share = DIVIDE(SUM(Complaints[on_time]), SUM(Complaints[answered]))
Theme share = DIVIDE([Total complaints], CALCULATE([Total complaints], ALL(Complaints[theme])))
```

`DIVIDE` returns an empty value instead of an error when nothing was answered. The share must
be a measure: averaging ready-made percentages would give small companies too much weight.

The measure is called `Answered complaints` because the table already has a column `answered`,
and Power BI does not allow the same name twice in one table.

## Page 1: Complaints about fraud, payments and access

![Page 1](report_page_1.png)

| Visual | Fields |
|---|---|
| Cards | Total complaints; On-time share; Theme share filtered to Fraud, shown as "Fraud share" |
| Line chart | axis `month`, values Total complaints, legend `theme`, y-axis maximum 10,000 |
| Bar chart | axis `problem`, values Total complaints, legend `theme`, filter: top 10 |
| Slicer | `product` |

The y-axis ends at 10,000 because January 2025 would flatten all other months. The subtitle
states the real value.

## Page 2 (planned): Are complaints answered on time?

![Page 2](page_2_layout.png)

| Visual | Fields |
|---|---|
| Cards | Answered complaints; On-time share; Late answers |
| Line chart | axis `month`, values On-time share, y-axis from 90% |
| Bar chart | axis `company`, values Late answers, filter: top 8, without "All other companies" |
| Table | `company`, Answered complaints, On-time share |

## Values to check against

| Measure | Without filters |
|---|---|
| Total complaints | 310,189 |
| Answered complaints | 307,199 |
| Late answers | 3,894 |
| On-time share | 98.7% |
| Fraud / Payment errors / Access problems | 35.9% / 54.0% / 10.2% |
