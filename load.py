"""Download CFPB complaints, check every row and load them into SQLite.

python load.py                                             download and load
python load.py --folder data/sample --db data/sample.db    load the example files
"""
import argparse
import csv
import re
import sqlite3
import subprocess
import sys
import time
import urllib.parse
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

API = ("https://www.consumerfinance.gov/data-research/consumer-complaints"
       "/search/api/v1/")
HERE = Path(__file__).parent
RAW = HERE / "data" / "raw"
DB = HERE / "data" / "complaints.db"

PRODUCTS = [
    "Checking or savings account",
    "Credit card",
    "Prepaid card",
    "Money transfer, virtual currency, or money service",
]

# CSV heading -> database column
COLUMNS = {
    "Complaint ID": "complaint_id",
    "Date received": "date_received",
    "Date sent to company": "date_sent",
    "Product": "product",
    "Sub-product": "sub_product",
    "Issue": "issue",
    "Sub-issue": "sub_issue",
    "Company": "company",
    "State": "state",
    "Submitted via": "submitted_via",
    "Company response to consumer": "company_response",
    "Timely response?": "timely",
}

FIRST_COMPLAINT = date(2011, 12, 1)  # the public database starts here
PAUSE = 31  # the API allows two CSV exports per minute


class LoadError(Exception):
    """A problem the user can fix. The message is shown without a traceback."""


def parse_month(text):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        raise LoadError(f"'{text}' is not a month. Write it as YYYY-MM, for example 2025-03.")
    return int(text[:4]), int(text[5:])


def months(start, end):
    """Yield (first day, last day) for every month from 'YYYY-MM' to 'YYYY-MM'.

    One export may hold 100,000 rows at most, so the period is split.
    """
    (year, month), stop = parse_month(start), parse_month(end)
    if (year, month) > stop:
        raise LoadError(f"The start month {start} is after the end month {end}.")
    while (year, month) <= stop:
        first = date(year, month, 1)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
        yield first, date(year, month, 1) - timedelta(days=1)


def build_url(first, last):
    params = [("format", "csv"), ("no_aggs", "true"),
              ("date_received_min", first), ("date_received_max", last)]
    params += [("product", p) for p in PRODUCTS]
    return API + "?" + urllib.parse.urlencode(params)


def download(first, last, target, tries=4):
    """Save one month as CSV. A partial download never gets the final name.

    curl is used because the site refuses Python's built-in HTTP client.
    """
    part = target.with_suffix(".part")
    for attempt in range(1, tries + 1):
        started = time.monotonic()
        try:
            result = subprocess.run(
                ["curl", "--fail", "--silent", "--show-error", "--max-time", "300",
                 "--output", str(part), build_url(first, last)],
                capture_output=True, text=True)
        except FileNotFoundError:
            raise LoadError("The program 'curl' is needed for the download but is "
                            "not installed.") from None
        time.sleep(max(0, PAUSE - (time.monotonic() - started)))
        if result.returncode == 0:
            part.replace(target)
            return
        print(" ", result.stderr.strip())
    raise LoadError(f"{target.stem} could not be downloaded after {tries} tries. Check the "
                    "internet connection and start again. Finished months are kept.")


def clean(value):
    """The export writes missing values as '', 'None' or 'N/A'."""
    value = (value or "").strip()
    return None if value in ("", "None", "N/A") else value


def parse_date(value):
    """Return the day of '2025-03-10' or '2025-03-10T09:30:00.000Z', else None."""
    if not value or not re.fullmatch(r"\d{4}-\d{2}-\d{2}(T.*)?", value):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:  # for example 30 February
        return None


def check(record, today):
    """Return why a row cannot be used, or None if it is fine."""
    if not re.fullmatch(r"[1-9][0-9]*", record["complaint_id"] or ""):
        return "complaint ID missing or not a number"
    if record["date_received"] is None:
        return "date received missing"
    received = parse_date(record["date_received"])
    if received is None:
        return "date received is not a valid date"
    if received > today:
        return "date received is in the future"
    if received < FIRST_COMPLAINT:
        return "date received is before the database started"
    if record["date_sent"] is not None:
        sent = parse_date(record["date_sent"])
        if sent is None:
            return "date sent is not a valid date"
        if sent < received:
            return "date sent is before date received"
    for column in ("product", "company", "company_response"):
        if record[column] is None:
            return f"{column.replace('_', ' ')} missing"
    if record["timely"] not in ("Yes", "No"):
        return "timely response is not Yes or No"
    return None


def read_csv(path):
    """Yield (line number, record) for every row. Raise LoadError for a broken file."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise LoadError(f"{path.name} is empty.")
            missing = [name for name in COLUMNS if name not in reader.fieldnames]
            if missing:
                raise LoadError(f"{path.name} is not a complaint export. "
                                f"Missing columns: {', '.join(missing)}.")
            for row in reader:
                record = {new: clean(row[old]) for old, new in COLUMNS.items()}
                # None as key: too many values. None as value: too few.
                record["broken"] = None in row or None in row.values()
                yield reader.line_num, record
    except UnicodeDecodeError:
        raise LoadError(f"{path.name} is not saved as UTF-8 text.") from None
    except csv.Error as error:
        raise LoadError(f"{path.name} cannot be read as CSV: {error}.") from None
    except OSError as error:
        raise LoadError(f"{path.name} cannot be opened: {error.strerror}.") from None


def load(paths, db, today=None):
    """Build the database from the CSV files and return the row counts.

    The new database replaces the old one only if everything worked.
    """
    today = today or date.today()
    if not paths:
        raise LoadError("No CSV files found.")
    new_db = Path(f"{db}.new")
    new_db.unlink(missing_ok=True)
    con = sqlite3.connect(new_db)
    try:
        counts = fill(con, paths, today)
    except BaseException:
        con.close()
        new_db.unlink(missing_ok=True)
        raise
    con.close()
    new_db.replace(db)
    return counts


def fill(con, paths, today):
    con.executescript((HERE / "sql" / "00_schema.sql").read_text(encoding="utf-8"))
    with open(HERE / "data" / "issue_map.csv", encoding="utf-8", newline="") as handle:
        con.executemany("INSERT INTO issue_map VALUES (:issue, :sub_issue, :theme)",
                        csv.DictReader(handle))
    names = list(COLUMNS.values())
    insert = (f"INSERT INTO complaints ({', '.join(names)}) "
              f"VALUES ({', '.join(':' + n for n in names)})")
    counts = Counter(read=0, stored=0, duplicates=0, rejected=0)
    seen = {}  # complaint ID -> fingerprint of the row that was stored
    for path in paths:
        good, skipped = [], []
        for line, record in read_csv(path):
            counts["read"] += 1
            broken = record.pop("broken")
            reason = "wrong number of values in the row" if broken else check(record, today)
            if reason:
                kind = "rejected"
            else:
                number = int(record["complaint_id"])
                record["complaint_id"] = number
                record["date_received"] = record["date_received"][:10]
                record["date_sent"] = record["date_sent"] and record["date_sent"][:10]
                fingerprint = hash(tuple(record.values()))
                if number not in seen:
                    seen[number] = fingerprint
                    good.append(record)
                    continue
                kind = "duplicates"
                reason = ("same complaint again" if seen[number] == fingerprint
                          else "same complaint ID with different values, first row kept")
            counts[kind] += 1
            skipped.append((path.name, line, record["complaint_id"], kind, reason))
        con.executemany(insert, good)
        con.executemany("INSERT INTO skipped_rows VALUES (?, ?, ?, ?, ?)", skipped)
    con.commit()
    counts["stored"] = con.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
    if counts["read"] != counts["stored"] + counts["duplicates"] + counts["rejected"]:
        raise LoadError("The row counts do not add up. The database was not changed.")
    if not counts["stored"]:
        raise LoadError("No usable complaints found. The database was not changed.")
    return counts


def report(counts, db):
    print(f"{counts['read']:,} rows read, {counts['stored']:,} stored, "
          f"{counts['duplicates']:,} duplicates, {counts['rejected']:,} rejected")
    con = sqlite3.connect(db)
    for kind, reason, number in con.execute(
            "SELECT kind, reason, COUNT(*) FROM skipped_rows GROUP BY 1, 2 ORDER BY 1, 3 DESC"):
        print(f"  {kind}: {reason} ({number:,})")
    con.close()


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", default="2024-01", help="first month, YYYY-MM")
    parser.add_argument("--end", default="2026-11", help="last month, YYYY-MM")
    parser.add_argument("--folder", type=Path, help="load the CSV files in this folder "
                        "instead of downloading")
    parser.add_argument("--db", type=Path, default=DB, help="database file to create")
    args = parser.parse_args(argv)
    if args.folder:
        if not args.folder.is_dir():
            raise LoadError(f"The folder {args.folder} does not exist.")
        paths = sorted(args.folder.glob("*.csv"))
    else:
        paths = download_all(args.start, args.end)
    if not args.db.parent.is_dir():
        raise LoadError(f"The folder {args.db.parent} does not exist.")
    report(load(paths, args.db), args.db)


def download_all(start, end):
    period = list(months(start, end))
    if period[-1][0] > date.today():
        raise LoadError(f"The end month {end} is in the future.")
    RAW.mkdir(parents=True, exist_ok=True)
    paths = []
    for first, last in period:
        path = RAW / f"{first:%Y-%m}.csv"
        if not path.exists():
            print("downloading", path.stem, flush=True)
            download(first, last, path)
        paths.append(path)
    return paths


if __name__ == "__main__":
    try:
        main()
    except LoadError as error:
        sys.exit(f"Error: {error}")
