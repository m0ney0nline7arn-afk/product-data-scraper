
import logging
from pathlib import Path

import pandas as pd

from src.config import OUTPUT_DIR, CSV_FILENAME, EXCEL_FILENAME

logger = logging.getLogger(__name__)


def export_products(df: pd.DataFrame) -> tuple[Path, Path]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    csv_path = OUTPUT_DIR / CSV_FILENAME
    excel_path = OUTPUT_DIR / EXCEL_FILENAME

    df.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig"
    )

    df.to_excel(
        excel_path,
        index=False,
        engine="openpyxl"
    )

    logger.info("CSV exported: %s", csv_path)
    logger.info("Excel exported: %s", excel_path)

    return csv_path, excel_path
