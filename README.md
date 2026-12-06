
# Product Data Scraper

A Python web scraping project that extracts product information from [Books to Scrape](https://books.toscrape.com/), processes the collected data, removes duplicates, and exports structured datasets to CSV and Excel.

## Features

- Automatic discovery of product categories
- Full catalogue pagination
- Extraction of product information from all 50 categories
- HTTP error handling and automatic retries
- Exponential backoff for temporary network failures
- Duplicate detection and removal
- Data cleaning and validation
- CSV and Excel export
- Logging of scraping operations
- Automated tests with pytest

## Project Results

| Metric                 |  Result |
| ---------------------- | ------: |
| Products collected     |   1,000 |
| Categories processed   |      50 |
| Duplicate product URLs |       0 |
| Missing values         |       0 |
| Automated tests passed | 13 / 13 |

## Extracted Data

Each product record contains:

| Field            | Description           |
| ---------------- | --------------------- |
| `product_name` | Product title         |
| `price`        | Product price         |
| `rating`       | Rating from 1 to 5    |
| `availability` | Stock availability    |
| `product_url`  | Product page URL      |
| `category`     | Product category      |
| `scraped_at`   | Extraction timestamp  |
| `source_url`   | Source catalogue page |

## Tech Stack

- Python
- Requests
- BeautifulSoup4
- Pandas
- OpenPyXL
- Pytest

## Project Structure

```text
product-data-scraper/
├── src/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── scraper.py
│   ├── parser.py
│   ├── processor.py
│   └── exporter.py
├── tests/
│   ├── __init__.py
│   ├── test_parser.py
│   ├── test_processor.py
│   ├── test_exporter.py
│   └── test_scraper.py
├── scripts/
│   └── check_output.py
├── output/
│   ├── products.csv
│   └── products.xlsx
├── logs/
├── .gitignore
├── LICENSE
├── README.md
└── requirements.txt
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/m0ney0nline7arn-afk/product-data-scraper.git
cd product-data-scraper
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the environment

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Linux / macOS:

```bash
source .venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

## Usage

Run the scraper from the project root:

```bash
python -m src.main
```

The scraper automatically discovers categories, navigates through available pages, extracts product information, processes the data, and exports the results.

## Output

Generated files are saved in the `output/` directory:

- `products.csv`
- `products.xlsx`

Scraping logs are saved in `logs/scraper.log`.

## Configuration

Scraping parameters can be adjusted in `src/config.py`:

| Setting             | Description                                                    |
| ------------------- | -------------------------------------------------------------- |
| `BASE_URL`        | Target website                                                 |
| `MAX_PAGES`       | Maximum pages per category; `None` means all available pages |
| `REQUEST_TIMEOUT` | HTTP request timeout                                           |
| `REQUEST_DELAY`   | Delay between successful requests                              |
| `MAX_RETRIES`     | Maximum number of retries                                      |
| `BACKOFF_FACTOR`  | Exponential backoff multiplier                                 |

## Testing

Run the automated test suite:

```bash
pytest -v
```

Tests cover:

- Product and category parsing
- Pagination handling
- Data processing and duplicate removal
- CSV and Excel exports
- HTTP request handling
- Retry behavior

## Responsible Scraping

This project is intended for educational and demonstration purposes.

Use reasonable request delays, respect website terms and access policies, and avoid overloading the target server.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
