# Wikimedia Affiliate Data Check

Wikimedia publishes two public tables about its affiliates, the local and topic-based groups around the world. One tracks their reports. The other holds their agreement dates and reporting due dates. This project joins the two and lists where they don't seem to agree.

I raise these as **questions, not errors**. I only used public data, and Wikimedia may have reasons I can't see.

## Main finding

On 24 December 2026, **all 187 reporting due dates had already passed**, while 167 affiliates were marked "Compliant". The due dates may no longer be maintained, or may mean something different from what the column name suggests.

## What I checked

| Check | Affiliates |
|---|---|
| Reporting month and due date are two or more months apart | 24 |
| Due date is two or more years behind the latest report | 17 |
| Financial report shows "-" where similar groups say "Not Required" | 13 |
| Compliant, but the latest report is two or more years older than expected | 4 |
| Fiscal year is not 12 months | 4 |
| Language or year label written differently | 4 |
| Marked late, while groups with the same details are Compliant | 2 |
| Compliant chapter with no financial report listed | 1 |
| Due date is before the agreement date | 1 |
| Listed in only one table | 1 |
| Names or types differ between the tables | 0 |

That is 71 questions about 54 affiliates.

## Examples

- **Wikimedia Tunisia User Group (TUN):** the 2024-25 report is listed, but the due date is still December 2023.
- **WikiWomen's User Group (WKW):** six groups share the same type, fiscal year, reporting month and latest report. Five are Compliant and this one is past due. Its own page lists nothing newer than the 2024 annual report, so "past due" looks fair. The question is why the other five are Compliant.
- **Wikimedia Thailand (TH):** a chapter marked Compliant with no financial report listed. Does "Compliant" cover both reports, or only the activities report?
- **Wikimedia MKD (MKD):** the due date is 11 months before the agreement date, and the group is missing from the Reports table.

## How it works

1. `pull_affiliates.py` downloads both tables through Wikimedia's API, saves untouched copies and joins them on the affiliate code. Groups found in only one table are kept.
2. `check_affiliates.py` runs the checks and saves every question to `data/issues.csv`. It never changes the data.

```
pip install pandas lxml requests
python pull_affiliates.py
python check_affiliates.py
```

## Limits

- A report label such as "2022-23" can be read two ways, so I ignored one-year gaps.
- I compared the two tables with each other. Only WikiWomen's was also checked against the group's own page.
- The tables can change. `data/source_log.csv` records the page versions used.

## Source

[Reports](https://meta.wikimedia.org/wiki/Wikimedia_Affiliates_Data_Portal/Reports) and [Organizations Information](https://meta.wikimedia.org/wiki/Wikimedia_Affiliates_Data_Portal/Organizations_Information) on Meta-Wiki, available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
