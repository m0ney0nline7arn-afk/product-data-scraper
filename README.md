# Product Data Scraper

A Python-based web scraping tool that collects product information from [Books to Scrape](https://books.toscrape.com/), processes the extracted data, and exports it to CSV and Excel files.

## Features

- Extracts product data from all available catalogue pages.
- Automatically discovers and scrapes product categories.
- Collects data from 50 categories and 1,000 products.
- Handles HTTP errors, timeouts, and temporary network failures.
- Retries failed requests with exponential backoff.
- Removes duplicate products using product URLs.
- Validates and processes extracted data.
- Exports results to CSV and Excel.
- Logs scraping activity and errors.
- Includes automated tests with pytest.

## Data Fields

Each product contains the following fields:


| Field          | Description                 |
| ---------------- | ----------------------------- |
| `product_name` | Product title               |
| `price`        | Product price               |
| `rating`       | Rating from 1 to 5          |
| `availability` | Stock availability          |
| `product_url`  | Product page URL            |
| `category`     | Product category            |
| `scraped_at`   | Date and time of extraction |
| `source_url`   | Source catalogue page       |

## Tech Stack

- Python
- Requests
- BeautifulSoup4
- Pandas
- OpenPyXL
- Pytest

## Project Structure

```text
01_product_data_scraper/
│
├── src/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── scraper.py
│   ├── parser.py
│   ├── processor.py
│   └── exporter.py
│
├── tests/
│   ├── __init__.py
│   ├── test_parser.py
│   ├── test_processor.py
│   ├── test_exporter.py
│   └── test_scraper.py
│
├── scripts/
│   └── check_output.py
│
├── output/
├── logs/
├── requirements.txt
├── README.md
└── .gitignore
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

### 3. Activate the virtual environment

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

The scraper will:

1. Open the website.
2. Discover available product categories.
3. Navigate through category pages.
4. Extract product information.
5. Process and validate the collected data.
6. Remove duplicate products.
7. Export the results.

## Output

The generated files are saved in the `output/` directory:

- `products.csv`
- `products.xlsx`

Scraping logs are saved in:

```text
logs/scraper.log
```

## Configuration

Scraping parameters can be changed in `src/config.py`.

Available settings include:

- `BASE_URL` — target website.
- `MAX_PAGES` — maximum pages per category (`None` means all available pages).
- `REQUEST_TIMEOUT` — HTTP request timeout.
- `REQUEST_DELAY` — delay between successful requests.
- `MAX_RETRIES` — maximum number of retries.
- `BACKOFF_FACTOR` — exponential backoff multiplier.

## Testing

Run the automated test suite:

```bash
pytest -v
```

The tests cover:

- Product parsing.
- Category and pagination parsing.
- Data processing.
- Duplicate removal.
- CSV and Excel exports.
- HTTP request handling and retries.

## Validation Results

Latest successful run:


| Metric                 |  Result |
| ------------------------ | --------: |
| Products collected     |   1,000 |
| Categories             |      50 |
| Duplicate product URLs |       0 |
| Missing values         |       0 |
| Automated tests passed | 13 / 13 |

## Limitations

- The scraper is configured for the Books to Scrape website.
- Website structure changes may require parser updates.
- Network availability and server responses can affect scraping results.

## Responsible Scraping

This project is intended for educational and demonstration purposes.

Use reasonable request delays, respect website terms and access policies, and avoid overloading the target server.

## License

MIT

```

```
