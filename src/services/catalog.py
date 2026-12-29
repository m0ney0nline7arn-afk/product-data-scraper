"""Импорт каталога с явным отчётом о конфликтах."""

from io import BytesIO
import sqlite3
from zipfile import BadZipFile
from openpyxl.utils.exceptions import InvalidFileException

import pandas as pd


def import_catalog(repo, content: bytes, format: str):
    if not content:
        raise ValueError("Файл пуст")
    if format.lower() not in {"csv", "xlsx"}:
        raise ValueError("Поддерживаются CSV и XLSX")
    try:
        if format.lower() == "csv":
            frame = pd.read_csv(BytesIO(content), dtype=str, keep_default_na=False,
                                encoding="utf-8-sig", sep=None, engine="python")
        elif format.lower() == "xlsx":
            frame = pd.read_excel(BytesIO(content), dtype=str, keep_default_na=False, engine="openpyxl")
    except (ValueError, UnicodeError, OSError,
            BadZipFile, InvalidFileException) as exc:
        raise ValueError("Не удалось прочитать файл каталога") from exc
    if not {"sku", "name"}.issubset(frame.columns):
        raise ValueError("Нужны столбцы sku и name")
    report = {"created": 0, "errors": []}
    for index, row in frame.iterrows():
        try:
            repo.save_product(row["sku"], row["name"], row.get("brand", ""),
                              row.get("category", ""), row.get("unit", "шт."))
            report["created"] += 1
        except sqlite3.IntegrityError:
            report["errors"].append({"row": index + 2, "reason": "Конфликт SKU", "sku": row["sku"]})
        except ValueError as exc:
            report["errors"].append({"row": index + 2, "reason": str(exc), "sku": row["sku"]})
    return report
