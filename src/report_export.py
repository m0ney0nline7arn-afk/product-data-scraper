"""Подготовка одинаковых выборок для просмотра, CSV и Excel."""

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO, StringIO
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.services.reports import REPORT_TYPES

LABELS = {
    "sku": "Артикул", "product_name": "Товар", "category": "Категория",
    "source_name": "Источник", "price_minor": "Цена", "currency": "Валюта",
    "stock": "Наличие", "observed_at": "Проверено (UTC)", "run_id": "Запуск",
    "delta_minor": "Изменение цены", "base_delta_minor": "Разница с базовой",
    "stale": "Устарело", "minimum": "Минимум", "kind": "Тип изменения",
    "old_value": "Было", "new_value": "Стало", "difference_minor": "Разница",
    "percent": "Изменение, %", "created_at": "Дата (UTC)", "status": "Статус",
    "reason": "Причина",
}
SCHEMAS = {
    REPORT_TYPES[0]: ("sku", "product_name", "category", "source_name", "price_minor", "currency",
                      "stock", "observed_at", "delta_minor", "base_delta_minor", "stale", "minimum"),
    REPORT_TYPES[1]: ("sku", "product_name", "category", "source_name", "price_minor", "currency",
                      "stock", "observed_at", "run_id"),
    REPORT_TYPES[2]: ("sku", "product_name", "category", "source_name", "kind", "old_value",
                      "new_value", "currency", "difference_minor", "percent", "created_at"),
    REPORT_TYPES[3]: ("run_id", "sku", "product_name", "source_name", "status", "price_minor",
                      "currency", "stock", "observed_at", "reason", "created_at"),
    REPORT_TYPES[4]: ("run_id", "product_name", "category", "source_name", "reason", "created_at"),
}
VALUES = {
    "in_stock": "В наличии", "out_of_stock": "Нет в наличии", "unknown": "Неизвестно",
    "price_up": "Повышение цены", "price_down": "Снижение цены", "significant": "Существенное изменение",
    "stock_in": "Появление", "stock_out": "Исчезновение", "success": "Успешно", "error": "Ошибка",
}
MONEY = {"price_minor", "delta_minor", "base_delta_minor", "difference_minor"}
DATES = {"observed_at", "created_at"}


@dataclass
class Report:
    headers: list[str]
    rows: list[list]
    fields: tuple[str, ...]


def prepare_report(rows, kind):
    fields = SCHEMAS[kind]
    output = []
    for row in rows:
        values = []
        for field in fields:
            value = row.get(field)
            if value is not None:
                if field in MONEY:
                    value = Decimal(int(value)) / 100
                elif field in {"old_value", "new_value"}:
                    value = (Decimal(value) / 100 if row.get("kind") in
                             {"price_up", "price_down", "significant"} else VALUES.get(value, value))
                elif field in DATES:
                    value = datetime.fromisoformat(value.replace("Z", "+00:00"))
                    if value.tzinfo:
                        value = value.astimezone(timezone.utc).replace(tzinfo=None)
                elif field in {"stock", "kind", "status"}:
                    value = VALUES.get(value, value)
                elif field in {"stale", "minimum"}:
                    value = "Да" if value else "Нет"
                elif field == "percent":
                    value = Decimal(str(value))
            values.append(value)
        output.append(values)
    return Report([LABELS[f] for f in fields], output, fields)


def csv_bytes(report, delimiter=";"):
    stream = StringIO(newline="")
    writer = csv.writer(stream, delimiter=delimiter)
    writer.writerow(report.headers)
    for row in report.rows:
        writer.writerow(v.isoformat(sep=" ", timespec="seconds") if isinstance(v, datetime) else v for v in row)
    return stream.getvalue().encode("utf-8-sig")


def excel_bytes(report, title="Отчёт"):
    if len(report.rows) > 1_048_575:
        raise ValueError("Слишком много строк для одного листа Excel")
    book = Workbook()
    sheet = book.active
    sheet.title = re.sub(r"[\\/*?:\[\]]", "_", title).strip("'")[:31] or "Отчёт"
    book.properties.title = title
    sheet.append(report.headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1E293B")
        cell.alignment = Alignment(vertical="center")
    sheet.row_dimensions[1].height = 26
    widths = [len(h) for h in report.headers]
    for row_index, row in enumerate(report.rows, 2):
        sheet.append(row)
        for i, value in enumerate(row):
            cell = sheet.cell(row_index, i + 1)
            if isinstance(value, str):
                cell.data_type = "s"
            if isinstance(value, datetime):
                cell.number_format = "dd.mm.yyyy hh:mm:ss"
            elif isinstance(value, Decimal):
                cell.number_format = "#,##0.00"
            widths[i] = max(widths[i], 19 if isinstance(value, datetime) else len(str(value or "")))
    for i, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(i)].width = min(55, max(12, width + 3))
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    stream = BytesIO()
    book.save(stream)
    return stream.getvalue()


def report_filename(title, kind):
    stem = re.sub(r"[^\w -]+", "_", f"{title} - {kind}", flags=re.UNICODE).strip(" _-")
    return stem[:100] or "report"
