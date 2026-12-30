"""The tests use a few invented complaints with a known result, no download."""
import csv
import sqlite3
from datetime import date

import pytest

import export
import load

HEADER = ["Date received", "Product", "Sub-product", "Issue", "Sub-issue",
          "Company public response", "Company", "State", "ZIP code", "Tags",
          "Submitted via", "Date sent to company", "Company response to consumer",
          "Timely response?", "Complaint ID"]


def row(number, day="2025-03-10", issue="Fraud or scam", sub_issue="None",
        company="Bank A", response="Closed with explanation", timely="Yes"):
    return [f"{day}T10:00:00.000Z", "Credit card", "None", issue, sub_issue, "None",
            company, "NY", "10001", "None", "Web", f"{day}T11:00:00.000Z",
            response, timely, str(number)]


@pytest.fixture
def database(tmp_path):
    """Build a database from rows and return a connection plus the row counts."""
    def build(rows):
        path = tmp_path / "part.csv"
        with open(path, "w", newline="", encoding="utf-8") as handle:
            csv.writer(handle).writerows([HEADER, *rows])
        counts = load.load([path], tmp_path / "test.db", today=date(2025, 6, 1))
        return sqlite3.connect(tmp_path / "test.db"), counts
    return build


def test_period_is_split_into_months():
    parts = list(load.months("2024-12", "2025-02"))
    assert parts == [(date(2024, 12, 1), date(2024, 12, 31)),
                     (date(2025, 1, 1), date(2025, 1, 31)),
                     (date(2025, 2, 1), date(2025, 2, 28))]


@pytest.mark.parametrize("start, end, message", [
    ("2025-13", "2025-12", "not a month"),
    ("March", "2025-12", "not a month"),
    ("2025-05", "2025-04", "after the end month"),
])
def test_wrong_period_is_explained(start, end, message):
    with pytest.raises(load.LoadError, match=message):
        list(load.months(start, end))


def test_same_complaint_is_stored_once(database):
    con, counts = database([row(1), row(1), row(2)])
    assert (counts["read"], counts["stored"], counts["duplicates"]) == (3, 2, 1)
    assert con.execute("SELECT reason FROM skipped_rows").fetchall() == [
        ("same complaint again",)]


def test_same_id_with_other_values_keeps_the_first_row(database):
    con, counts = database([row(1, company="Bank A"), row(1, company="Bank B")])
    assert counts["duplicates"] == 1
    assert con.execute("SELECT company FROM complaints").fetchall() == [("Bank A",)]
    assert "different values" in con.execute("SELECT reason FROM skipped_rows").fetchone()[0]


BAD_ROWS = [
    ("Complaint ID", "", "complaint ID missing or not a number"),
    ("Complaint ID", "12a", "complaint ID missing or not a number"),
    ("Complaint ID", "0", "complaint ID missing or not a number"),
    ("Date received", "", "date received missing"),
    ("Date received", "2025-02-30", "date received is not a valid date"),
    ("Date received", "10.03.2025", "date received is not a valid date"),
    ("Date received", "2025-W11-1", "date received is not a valid date"),
    ("Date received", "2025-06-02", "date received is in the future"),
    ("Date received", "2011-11-30", "date received is before the database started"),
    ("Date sent to company", "soon", "date sent is not a valid date"),
    ("Date sent to company", "2025-03-09", "date sent is before date received"),
    ("Product", "None", "product missing"),
    ("Company", "  ", "company missing"),
    ("Company response to consumer", "N/A", "company response missing"),
    ("Timely response?", "", "timely response is not Yes or No"),
    ("Timely response?", "maybe", "timely response is not Yes or No"),
]


@pytest.mark.parametrize("column, value, reason", BAD_ROWS)
def test_bad_row_is_left_out_and_the_reason_is_kept(database, column, value, reason):
    bad = row(2)
    bad[HEADER.index(column)] = value
    con, counts = database([row(1), bad])
    assert (counts["stored"], counts["rejected"]) == (1, 1)
    assert con.execute("SELECT line, reason FROM skipped_rows").fetchall() == [(3, reason)]


@pytest.mark.parametrize("day", ["2011-12-01", "2025-06-01"])
def test_first_and_last_possible_day_are_accepted(database, day):
    _, counts = database([row(1, day=day)])
    assert counts["stored"] == 1


@pytest.mark.parametrize("bad", [row(2)[:-1], row(2) + ["extra"]])
def test_row_with_wrong_number_of_values_is_rejected(database, bad):
    con, counts = database([row(1), bad])
    assert (counts["stored"], counts["rejected"]) == (1, 1)


def test_missing_values_become_null(database):
    con, _ = database([row(1, issue="")])
    assert con.execute("SELECT issue, sub_issue FROM complaints").fetchone() == (None, None)


@pytest.mark.parametrize("content, message", [
    (b"", "is empty"),
    (b"Complaint ID,Company\n1,Bank A\n", "Missing columns: Date received"),
    (",".join(HEADER).encode() + b"\n\xff\xfe\n", "not saved as UTF-8"),
    (",".join(HEADER).encode() + b"\n", "No usable complaints"),
])
def test_unusable_file_is_explained_and_the_old_database_stays(tmp_path, content, message):
    path, db = tmp_path / "bad.csv", tmp_path / "test.db"
    path.write_bytes(content)
    db.write_text("old database")
    with pytest.raises(load.LoadError, match=message):
        load.load([path], db)
    assert db.read_text() == "old database"
    assert not (tmp_path / "test.db.new").exists()


def test_folder_without_files_is_explained(tmp_path):
    with pytest.raises(load.LoadError, match="No CSV files"):
        load.main(["--folder", str(tmp_path), "--db", str(tmp_path / "x.db")])


def test_failed_download_is_explained(tmp_path, monkeypatch):
    monkeypatch.setattr(load, "PAUSE", 0)
    monkeypatch.setattr(load, "API", "http://127.0.0.1:9/")
    with pytest.raises(load.LoadError, match="could not be downloaded after 2 tries"):
        load.download(date(2025, 1, 1), date(2025, 1, 31), tmp_path / "2025-01.csv", tries=2)
    assert not (tmp_path / "2025-01.csv").exists()


def test_export_without_a_database_is_explained(tmp_path):
    with pytest.raises(export.ExportError, match="Run load.py first"):
        export.main(["--db", str(tmp_path / "missing.db")])
    assert not (tmp_path / "missing.db").exists()


def test_export_from_a_wrong_file_is_explained(tmp_path):
    path = tmp_path / "wrong.db"
    path.write_text("this is not a database, only text")
    with pytest.raises(export.ExportError, match="not a complaint database"):
        export.main(["--db", str(path)])


def test_example_files_run_from_start_to_end(tmp_path, capsys):
    db = tmp_path / "sample.db"
    load.main(["--folder", str(load.HERE / "data" / "sample"), "--db", str(db)])
    assert "34 rows read, 24 stored, 2 duplicates, 8 rejected" in capsys.readouterr().out
    export.main(["--db", str(db), "--out", str(tmp_path)])
    assert (tmp_path / "powerbi" / "complaints_powerbi.xlsx").exists()
    assert len(list((tmp_path / "results").glob("*.csv"))) == 8


def test_theme_depends_on_issue_and_sub_issue(database):
    con, _ = database([
        row(1),
        row(2, issue="Managing an account", sub_issue="Banking errors"),
        row(3, issue="Managing an account", sub_issue="Problem accessing account"),
        row(4, issue="Managing an account", sub_issue="Fee problem"),
    ])
    themes = [t for t, in con.execute("SELECT theme FROM v_complaints ORDER BY complaint_id")]
    assert themes == ["Fraud", "Payment errors", "Access problems", "Other"]


def test_open_complaints_do_not_count_as_answered(database):
    con, _ = database([row(1), row(2, timely="No"), row(3, response="In progress"),
                       row(4, issue="Something else", timely="No")])
    _, rows = export.run(con, "04_timely_by_month")
    assert rows == [("2025-03", 2, 1, 50.0)]


def test_small_companies_are_left_out_of_the_ranking(database):
    con, _ = database([row(n, timely="No" if n <= 10 else "Yes") for n in range(1, 1001)]
                      + [row(5000, company="Bank B", timely="No")])
    _, rows = export.run(con, "05_timely_by_company")
    assert rows == [("Bank A", 1000, 10, 99.0)]


def test_unusual_month_is_found_and_empty_months_count_as_zero(database):
    days = ["2025-01-05"] * 300 + ["2025-03-05"] * 300 + ["2025-04-05"] * 800
    rows = [row(n, day=day) for n, day in enumerate(days, start=1)]
    rows.append(row(9999, day="2025-02-05", company="Bank B"))
    con, _ = database(rows)
    _, found = export.run(con, "07_unusual_months")
    assert found == [("Bank A", "Fraud", "2025-04", 800, 200.0, 4.0)]


def test_year_over_year_ignores_december(database):
    con, _ = database([row(1, day="2024-03-01"), row(2, day="2024-12-01"),
                       row(3, day="2025-03-01"), row(4, day="2025-04-01")])
    _, rows = export.run(con, "03_year_over_year")
    assert rows == [("Fraud", 2025, 2, 1, 100.0)]


def test_powerbi_table_adds_up_to_the_queries(database):
    con, _ = database([row(1), row(2, timely="No"), row(3, response="In progress"),
                       row(4, company="Bank B"), row(5, issue="Something else")])
    _, rows = export.run(con, "09_powerbi_table")
    assert [sum(r[i] for r in rows) for i in (5, 6, 7)] == [4, 3, 2]


def test_every_map_line_has_a_known_theme():
    with open(load.HERE / "data" / "issue_map.csv", encoding="utf-8", newline="") as handle:
        themes = {line["theme"] for line in csv.DictReader(handle)}
    assert themes == {"Fraud", "Payment errors", "Access problems"}
