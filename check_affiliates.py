"""
Step 2: check the joined affiliate table and list everything worth asking about.

Run:      python check_affiliates.py        (after pull_affiliates.py)
Reads:    data/affiliates_merged.csv, data/source_log.csv
Creates:  data/issues.csv     one line per question: which group, what was found, what to ask

Nothing is corrected here. The original values stay as they were published.
"""

import sys
from pathlib import Path

import pandas as pd

# ---------- 1. Settings ----------
DATA = Path(__file__).resolve().parent / "data"
MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1)}
SAME_TYPE = {"WUG": "UG", "AOrg": "AO"}   # the two pages use different short names
YEAR_GAP = 2    # "2022-23" can be read two ways, so a one-year gap proves nothing
MONTH_GAP = 2   # some groups report one month later than others, so ignore one month


# ---------- 2. Load the table and work out the values we compare ----------
def month_number(text):
    """'Sept' -> 9. Anything that isn't a month -> blank."""
    return text.str.strip().str[:3].map(MONTHS)


def load():
    # Text stays text, so "-" and "Not Required" are kept exactly as published.
    t = pd.read_csv(DATA / "affiliates_merged.csv", dtype=str,
                    keep_default_na=False, encoding="utf-8-sig")

    # The two date styles need two different rules.
    t["due"] = pd.to_datetime(t["org_Reporting due date"], format="%Y-%m-%d", errors="coerce")
    t["agreed"] = pd.to_datetime(t["org_Agreement (DD/MM/YYYY)"], format="%d/%m/%Y", errors="coerce")

    # "Tunisia User Group (UG) bp" -> name "Tunisia User Group", type "UG"
    parts = t["org_Affiliate name"].str.extract(r"^(?P<name>.*?)\s*\((?P<type>\w+)\)\s*(?:bp)?$")
    t["org_name"], t["org_type"] = parts["name"], parts["type"]

    # "Jul - Jun" -> start month 7, end month 6
    year = t["rep_Fiscal Year"].str.split(" - ", expand=True).reindex(columns=[0, 1]).fillna("")
    t["fy_start"], t["fy_end"] = month_number(year[0]), month_number(year[1])

    # "2022-23 (en)" -> 2023, the year the latest report runs to
    t["report_to"] = pd.to_numeric(t["rep_Activities Reports"].str.extract(r"^20\d\d-(\d\d)\b")[0]) + 2000

    # The year the report due on that date should run to: the last financial year that had ended.
    not_ended_yet = t["due"].dt.month <= t["fy_end"]
    t["needed_to"] = (t["due"].dt.year - not_ended_yet.astype(int)).where(t["fy_end"].notna())
    return t


# ---------- 3. The checks ----------
def run_checks(t):
    """Return one line per issue."""
    issues = []

    def flag(check, rows, found, question):
        for _, row in t[rows.fillna(False).astype(bool)].iterrows():
            issues.append({"check": check, "code": row["code"],
                           "name": row["org_name"] or row["rep_Name"],
                           "found": found(row), "question": question})

    both = t["found_in"] == "both"
    compliant = t["rep_Notes on Reporting"] == "Compliant"
    formal = t["rep_Type"].isin(["Chap", "ThOrg"])
    finance = t["rep_Financial Reports"]
    ahead = t["report_to"] - t["needed_to"]
    due_month_gap = ((t["due"].dt.month - month_number(t["rep_Reporting Month"]) + 6) % 12 - 6).abs()

    flag("Only in one table", ~both,
         lambda r: f"Listed in {r['found_in']}",
         "Should this group be in both tables?")
    flag("Names differ", both & (t["rep_Name"] != t["org_name"]),
         lambda r: f"'{r['rep_Name']}' and '{r['org_name']}'",
         "Which name is current?")
    flag("Types differ", both & (t["rep_Type"].replace(SAME_TYPE) != t["org_type"]),
         lambda r: f"{r['rep_Type']} and {r['org_type']}",
         "Which type is current?")
    flag("Due before the agreement", t["due"] < t["agreed"],
         lambda r: f"Due {r['due']:%Y-%m-%d}, agreement {r['agreed']:%Y-%m-%d}",
         "Was one of these dates entered wrongly?")
    flag("Due date behind the report", ahead >= YEAR_GAP,
         lambda r: f"Report {r['rep_Activities Reports']}, due {r['due']:%Y-%m-%d}, {r['rep_Notes on Reporting']}",
         "Should the due date have moved on after this report?")
    flag("Compliant with an older report", compliant & (ahead <= -YEAR_GAP),
         lambda r: f"Report {r['rep_Activities Reports']}, due {r['due']:%Y-%m-%d}, Compliant",
         "Is a newer report missing from the table?")
    # Same type, year, reporting month and latest report: these rows should get the same result.
    facts = ["rep_Type", "rep_Fiscal Year", "rep_Reporting Month", "report_to"]
    judged = t["rep_Notes on Reporting"].isin(["Compliant", "Report past due"]) & t["report_to"].notna()
    results = t[judged].groupby(facts)["rep_Notes on Reporting"].transform("nunique").reindex(t.index)
    flag("Late, but similar groups are not", (results > 1) & ~compliant,
         lambda r: f"{r['rep_Activities Reports']}, {r['rep_Fiscal Year']}, due {r['rep_Reporting Month']}: "
                   "past due, but a matching group is Compliant",
         "Why do matching groups have different results?")
    flag("Due month differs", due_month_gap >= MONTH_GAP,
         lambda r: f"Reporting month {r['rep_Reporting Month']}, due {r['due']:%Y-%m-%d}",
         "Was an extension given, or is one of these wrong?")
    flag("Year is not 12 months", t["fy_start"].notna() & ((t["fy_end"] - t["fy_start"]) % 12 != 11),
         lambda r: f"Fiscal year {r['rep_Fiscal Year']}",
         "What is the correct financial year?")
    flag("No financial report", formal & compliant & ~finance.str.contains(r"\d{4}"),
         lambda r: f"{r['rep_Type']}, financial report '{r['rep_Financial Reports']}', Compliant",
         "Chapters usually need one. Is there an exception?")
    flag("Unclear blank", both & ~formal & compliant & (finance == "-"),
         lambda r: "Financial report is '-', where similar groups say 'Not Required'",
         "Does '-' mean not required, or not received?")
    labels = t["rep_Activities Reports"] + " | " + finance
    flag("Label written differently", labels.str.contains(r"[(\[][a-z]{4,}[)\]]|\d{4}-\d{4}"),
         lambda r: f"{r['rep_Activities Reports']} | {r['rep_Financial Reports']}",
         "Can this follow the usual style, such as 2022-23 (es)?")
    return pd.DataFrame(issues, columns=["check", "code", "name", "found", "question"])


# ---------- 4. Save and print a summary ----------
CHECKS = ["Only in one table", "Names differ", "Types differ", "Due before the agreement",
          "Due date behind the report", "Compliant with an older report",
          "Late, but similar groups are not", "Due month differs",
          "Year is not 12 months", "No financial report", "Unclear blank", "Label written differently"]


def main():
    t = load()
    downloaded = pd.to_datetime(
        pd.read_csv(DATA / "source_log.csv", encoding="utf-8-sig")["downloaded_utc"]).max().tz_localize(None)
    issues = run_checks(t)
    issues.to_csv(DATA / "issues.csv", index=False, encoding="utf-8-sig")

    print("WHOLE TABLE")
    print(f"  groups: {len(t)}")
    print(f"  due date already passed on {downloaded:%Y-%m-%d}: {(t['due'] < downloaded).sum()}")
    print(f"  of those, marked Compliant: {((t['due'] < downloaded) & (t['rep_Notes on Reporting'] == 'Compliant')).sum()}")
    print(f"  latest due date anywhere: {t['due'].max():%Y-%m-%d}")
    print("CHECKS")
    for check in CHECKS:
        codes = issues.loc[issues["check"] == check, "code"].tolist()
        more = " ..." if len(codes) > 6 else ""
        print(f"  {check}: {len(codes)}  {', '.join(codes[:6])}{more}")
    print(f"  total: {len(issues)} questions about {issues['code'].nunique()} groups")
    print(f"Saved to {DATA / 'issues.csv'}")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as problem:
        sys.exit(f"STOPPED: run pull_affiliates.py first ({problem.filename} is missing)")
    except PermissionError:
        sys.exit("STOPPED: issues.csv is open in another program. Close it and run this again.")
