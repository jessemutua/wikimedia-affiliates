"""
Step 1: pull Wikimedia's two public affiliate tables and join them.

Run:      python pull_affiliates.py
Needs:    pip install pandas lxml requests
Creates:  data/reports_raw.csv         the Reports table, untouched
          data/organisations_raw.csv   the Organisation details table, untouched
          data/affiliates_merged.csv   both tables joined on the affiliate code
          data/source_log.csv          which page versions were used, and when
"""

import re
import sys
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

# ---------- 1. Settings ----------
API = "https://meta.wikimedia.org/w/api.php"
CLIENT_NAME = "affiliate-data-check/0.1"
OUT = Path(__file__).resolve().parent / "data"

# For each table: the page it lives on, and the column that holds the code.
SOURCES = {
    "reports": ("Wikimedia_Affiliates_Data_Portal/Reports", "Affiliate Code"),
    "organisations": ("Wikimedia_Affiliates_Data_Portal/Organizations_Information", "Code"),
}


# ---------- 2. Download a page ----------
def fetch_page(page):
    """Return the page's HTML and its version number."""
    reply = requests.get(
        API,
        params={"action": "parse", "page": page, "prop": "text|revid",
                "format": "json", "formatversion": 2},
        headers={"User-Agent": CLIENT_NAME},
        timeout=30,
    )
    reply.raise_for_status()
    answer = reply.json()
    if "error" in answer:
        raise ValueError(f"Wikimedia said: {answer['error'].get('info', 'unknown error')}")
    return answer["parse"]["text"], answer["parse"]["revid"]


# ---------- 3. Turn the page into a table ----------
def read_table(html, code_column):
    """Find the table that has the code column and return it as text."""
    # The status is a tick or cross picture. Swap it for its label, Yes or No.
    html = re.sub(r'<img\b[^>]*\balt="(Yes|No)"[^>]*>', r"\1", html)

    # A line break inside a cell would glue two words together, so make it a space.
    html = re.sub(r"<br\s*/?>", " ", html)

    # keep_default_na=False stops pandas from turning text such as "NA" into a blank.
    tables = pd.read_html(StringIO(html), keep_default_na=False)
    for table in tables:
        table.columns = [" ".join(str(c).split()) for c in table.columns]
        if code_column in table.columns:
            table = table.astype(str).apply(lambda col: col.str.strip())
            return table.rename(columns={code_column: "code"})
    raise ValueError(f"No table with a '{code_column}' column. The page layout may have changed.")


# ---------- 4. Join the two tables ----------
def join_tables(reports, organisations):
    """Keep every affiliate, even if it appears in only one table."""
    left = reports.add_prefix("rep_").rename(columns={"rep_code": "code"})
    right = organisations.add_prefix("org_").rename(columns={"org_code": "code"})
    merged = left.merge(right, on="code", how="outer", indicator="found_in")
    merged["found_in"] = merged["found_in"].astype(str).replace(
        {"both": "both", "left_only": "reports only", "right_only": "organisations only"})
    return merged


def repeated_codes(table):
    return sorted(table.loc[table["code"].duplicated(keep=False), "code"].unique())


# ---------- 5. Run everything and print a summary ----------
def main():
    OUT.mkdir(exist_ok=True)
    tables, log = {}, []

    for name, (page, code_column) in SOURCES.items():
        html, version = fetch_page(page)
        tables[name] = read_table(html, code_column)
        tables[name].to_csv(OUT / f"{name}_raw.csv", index=False, encoding="utf-8-sig")
        log.append({"table": name, "page": page, "version": version,
                    "downloaded_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "rows": len(tables[name])})

    merged = join_tables(tables["reports"], tables["organisations"])
    merged.to_csv(OUT / "affiliates_merged.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(log).to_csv(OUT / "source_log.csv", index=False, encoding="utf-8-sig")

    print("ROWS")
    for name, table in tables.items():
        print(f"  {name}: {len(table)}")
    print("MATCHING")
    for label in ("both", "reports only", "organisations only"):
        rows = merged[merged["found_in"] == label]
        codes = "" if label == "both" else "  " + ", ".join(rows["code"])
        print(f"  {label}: {len(rows)}{codes}")
    print("REPEATED CODES")
    for name, table in tables.items():
        print(f"  {name}: {', '.join(repeated_codes(table)) or 'none'}")
    print(f"Saved to {OUT}")


if __name__ == "__main__":
    try:
        main()
    except (requests.RequestException, ValueError) as problem:
        sys.exit(f"STOPPED: {problem}")
