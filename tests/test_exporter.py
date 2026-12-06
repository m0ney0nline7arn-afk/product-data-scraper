
import pandas as pd

from src.exporter import export_products


def test_export_products(tmp_path, monkeypatch):
    import src.exporter as exporter

    monkeypatch.setattr(exporter, "OUTPUT_DIR", tmp_path)

    df = pd.DataFrame([
        {
            "product_name": "Test Book",
            "price": "£25.99",
            "rating": 3,
            "availability": "In stock",
            "product_url": "https://example.com/book",
            "category": "Travel",
            "scraped_at": "2026-12-06",
            "source_url": "https://example.com",
        }
    ])

    csv_path, excel_path = export_products(df)

    assert csv_path.exists()
    assert excel_path.exists()

    csv_data = pd.read_csv(csv_path)
    excel_data = pd.read_excel(excel_path)

    assert len(csv_data) == 1
    assert len(excel_data) == 1
    assert csv_data.iloc[0]["product_name"] == "Test Book"
