
import pandas as pd

from src.config import OUTPUT_DIR, CSV_FILENAME, EXCEL_FILENAME

csv_path = OUTPUT_DIR / CSV_FILENAME
excel_path = OUTPUT_DIR / EXCEL_FILENAME

print("CSV exists:", csv_path.exists())
print("Excel exists:", excel_path.exists())

if not csv_path.exists() or not excel_path.exists():
    raise FileNotFoundError("Output files are missing")

csv_df = pd.read_csv(csv_path)
excel_df = pd.read_excel(excel_path)

print("\nCSV rows:", len(csv_df))
print("Excel rows:", len(excel_df))

print("\nColumns:")
print(csv_df.columns.tolist())

print("\nMissing values:")
print(csv_df.isna().sum())

print("\nDuplicate URLs:", csv_df["product_url"].duplicated().sum())

print("\nUnique categories:", csv_df["category"].nunique())
print(csv_df["category"].value_counts().head(10))

print("\nRating distribution:")
print(csv_df["rating"].value_counts(dropna=False).sort_index())

print("\nSample:")
print(csv_df.head(5).to_string(index=False))

assert len(csv_df) == len(excel_df), "CSV and Excel row counts differ"
assert csv_df["product_url"].duplicated().sum() == 0, "Duplicate URLs found"
assert csv_df["product_name"].notna().all(), "Missing product names"

print("\nOUTPUT VALIDATION PASSED")
