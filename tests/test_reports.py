import csv
from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO, StringIO

from openpyxl import load_workbook
import pytest

from src.demo.seed import create_demo
from src.report_export import prepare_report, excel_bytes, csv_bytes, report_filename
from src.services.reports import REPORT_TYPES, report_rows
from src.storage import Database, Repository


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    root = tmp_path_factory.mktemp("reports")
    path = create_demo(root / "demo.sqlite3", real_path=root / "real.sqlite3",
                       anchor=datetime(2026, 1, 30, 12, tzinfo=timezone.utc))
    return Repository(Database(path))


@pytest.mark.parametrize("kind", REPORT_TYPES)
def test_report_formats(repo, kind):
    run = next(r["id"] for r in repo.runs() if r["status"] == "partial")
    rows = report_rows(repo, kind, run_id=run)
    assert rows
    report = prepare_report(rows[:20], kind)
    book = load_workbook(BytesIO(excel_bytes(report, "Отчёт / цены")), data_only=True)
    sheet = book.active
    assert sheet.freeze_panes == "A2"
    assert sheet.auto_filter.ref == sheet.dimensions
    assert [c.value for c in sheet[1]] == report.headers
    assert sheet.max_row == len(report.rows) + 1
    assert all(sheet.column_dimensions[c].width >= 12 for c in sheet.column_dimensions)
    parsed = list(csv.reader(StringIO(csv_bytes(report).decode("utf-8-sig")), delimiter=";"))
    assert parsed[0] == report.headers
    assert len(parsed) == sheet.max_row


def test_filters_and_money(repo):
    source = repo.sources()[0]["id"]
    category = repo.products()[0]["category"]
    rows = report_rows(repo, REPORT_TYPES[1], source_ids=(source,), categories=(category,),
                       start="2026-01-25T00:00:00.000000+00:00")
    assert rows and all(r["source_id"] == source and r["category"] == category for r in rows)
    assert all(r["observed_at"] >= "2026-01-25" for r in rows)
    report = prepare_report(rows[:1], REPORT_TYPES[1])
    index = report.fields.index("price_minor")
    assert report.rows[0][index] == Decimal(rows[0]["price_minor"]) / 100
    cell = load_workbook(BytesIO(excel_bytes(report))).active.cell(2, index + 1)
    assert cell.data_type == "n"
    assert cell.number_format == "#,##0.00"
    assert report_filename("Отчёт / цены", "История") == "Отчёт _ цены - История"


def test_event_values_and_run_errors(repo):
    rows = report_rows(repo, REPORT_TYPES[2])
    event = next(r for r in rows if r["kind"] == "price_down")
    report = prepare_report([event], REPORT_TYPES[2])
    assert report.rows[0][report.fields.index("old_value")] == Decimal(event["old_value"]) / 100
    run = next(r["id"] for r in repo.runs() if r["status"] == "partial")
    results = report_rows(repo, REPORT_TYPES[3], run_id=run)
    assert {r["status"] for r in results} == {"success", "error"}
    assert all(r["run_id"] == run for r in results)
