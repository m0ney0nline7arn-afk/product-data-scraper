
from pathlib import Path

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"

# Website settings
BASE_URL = "https://books.toscrape.com/"
MAX_PAGES = None
REQUEST_TIMEOUT = 15
REQUEST_DELAY = 1

MAX_RETRIES = 3
BACKOFF_FACTOR = 1

# Output settings
CSV_FILENAME = "products.csv"
EXCEL_FILENAME = "products.xlsx"
LOG_FILENAME = "scraper.log"

# Data fields
PRODUCT_FIELDS = [
    "product_name",
    "price",
    "rating",
    "availability",
    "product_url",
    "category",
    "scraped_at",
    "source_url",
]

# Create directories if they don't exist
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
