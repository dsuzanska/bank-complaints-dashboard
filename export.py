"""Run the SQL queries and save the results.

python export.py                                           full database
python export.py --db data/sample.db --out sample_output   example files

results/*.csv                     one file per query, 01 to 08
powerbi/complaints_powerbi.xlsx   the table for the planned Power BI report
"""
import argparse
import csv
import sqlite3
import sys
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.worksheet.table import Table, TableStyleInfo

HERE = Path(__file__).parent
DB = HERE / "data" / "complaints.db"


class ExportError(Exception):
    """A problem the user can fix. The message is shown without a traceback."""


def run(con, name):
    cursor = con.execute((HERE / "sql" / f"{name}.sql").read_text(encoding="utf-8"))
    return [column[0] for column in cursor.description], cursor.fetchall()


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def write_xlsx(path, header, rows):
    book = Workbook()
    sheet = book.active
    sheet.title = "Complaints"
    sheet.append(header)
    for month, *rest in rows:
        sheet.append([date.fromisoformat(month), *rest])
    for cell in sheet["A"][1:]:
        cell.number_format = "yyyy-mm-dd"
    for column, width in zip("ABCDEFGH", (12, 16, 48, 48, 42, 12, 12, 12)):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A2"
    table = Table(displayName="Complaints", ref=f"A1:H{len(rows) + 1}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
    sheet.add_table(table)
    book.save(path)


def open_database(path):
    """Open an existing database. sqlite3.connect alone would create an empty one."""
    if not path.exists():
        raise ExportError(f"The database {path} does not exist. Run load.py first.")
    con = sqlite3.connect(path)
    try:
        con.execute("SELECT 1 FROM v_complaints LIMIT 1")
    except sqlite3.DatabaseError:
        con.close()
        raise ExportError(f"{path} is not a complaint database. Run load.py again.") from None
    return con


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", type=Path, default=DB, help="database made by load.py")
    parser.add_argument("--out", type=Path, default=HERE, help="folder for the results")
    args = parser.parse_args(argv)
    con = open_database(args.db)
    try:
        for folder in ("results", "powerbi"):
            (args.out / folder).mkdir(parents=True, exist_ok=True)
        for path in sorted((HERE / "sql").glob("0[1-8]_*.sql")):
            header, rows = run(con, path.stem)
            write_csv(args.out / "results" / f"{path.stem}.csv", header, rows)
            print(f"{path.stem}: {len(rows)} rows")
        header, rows = run(con, "09_powerbi_table")
        if not rows:
            raise ExportError("No complaint belongs to a risk theme, so there is nothing "
                              "to write for Power BI.")
        write_xlsx(args.out / "powerbi" / "complaints_powerbi.xlsx", header, rows)
        print(f"Power BI table: {len(rows)} rows")
    except PermissionError as error:
        raise ExportError(f"{error.filename} cannot be written. "
                          "Is it open in another program?") from None
    finally:
        con.close()


if __name__ == "__main__":
    try:
        main()
    except ExportError as error:
        sys.exit(f"Error: {error}")
