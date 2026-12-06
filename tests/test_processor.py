
from src.processor import process_products


def test_remove_duplicate_products():
    products = [
        {
            "product_name": "Book A",
            "price": "£10.00",
            "rating": 5,
            "availability": "In stock",
            "product_url": "https://example.com/book-a",
            "category": "Travel",
            "scraped_at": "2026-12-06",
            "source_url": "https://example.com",
        },
        {
            "product_name": "Book A",
            "price": "£10.00",
            "rating": 5,
            "availability": "In stock",
            "product_url": "https://example.com/book-a",
            "category": "Travel",
            "scraped_at": "2026-12-06",
            "source_url": "https://example.com",
        },
    ]

    df = process_products(products)

    assert len(df) == 1
    assert df.iloc[0]["product_name"] == "Book A"


def test_empty_products():
    df = process_products([])

    assert df.empty
    assert len(df.columns) == 8


def test_remove_invalid_products():
    products = [
        {
            "product_name": "",
            "price": "£10.00",
            "rating": 5,
            "availability": "In stock",
            "product_url": "https://example.com/book",
            "category": "Travel",
            "scraped_at": "2026-12-06",
            "source_url": "https://example.com",
        }
    ]

    df = process_products(products)

    assert df.empty
