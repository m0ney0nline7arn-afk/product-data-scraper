
import logging

from src.config import (
    BASE_URL,
    MAX_PAGES,
    LOGS_DIR,
    LOG_FILENAME,
)
from src.scraper import ProductScraper
from src.parser import (
    parse_products,
    parse_next_page,
    parse_category_links,
)
from src.processor import process_products
from src.exporter import export_products


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(
                LOGS_DIR / LOG_FILENAME,
                encoding="utf-8",
            ),
            logging.StreamHandler(),
        ],
        force=True,
    )



def scrape_category(scraper, category):
    logger = logging.getLogger(__name__)

    category_name = category["name"]
    current_url = category["url"]
    products = []
    visited_urls = set()
    page_number = 0

    logger.info("Starting category: %s", category_name)

    while current_url:
        if current_url in visited_urls:
            logger.warning("Repeated URL detected: %s", current_url)
            break

        if MAX_PAGES is not None and page_number >= MAX_PAGES:
            logger.info("Maximum page limit reached: %s", category_name)
            break

        visited_urls.add(current_url)
        page_number += 1

        html = scraper.fetch_page(current_url)

        if html is None:
            logger.warning("Skipping unavailable page: %s", current_url)
            break

        page_products = parse_products(
            html,
            current_url,
            category_name,
        )
        products.extend(page_products)

        logger.info(
            "Category: %s | Page: %s | Products: %s",
            category_name,
            page_number,
            len(page_products),
        )

        current_url = parse_next_page(html, current_url)

    logger.info(
        "Finished category: %s | Pages: %s | Products: %s",
        category_name,
        page_number,
        len(products),
    )

    return products



def main():
    setup_logging()
    logger = logging.getLogger(__name__)

    logger.info("Product Data Scraper started")

    scraper = ProductScraper()

    try:
        homepage_html = scraper.fetch_page(BASE_URL)

        if homepage_html is None:
            logger.error("Unable to fetch homepage")
            return

        categories = parse_category_links(
            homepage_html,
            BASE_URL,
        )

        if not categories:
            logger.error("No categories found")
            return

        logger.info("Categories found: %s", len(categories))

        all_products = []

        for category in categories:
            products = scrape_category(scraper, category)
            all_products.extend(products)

        logger.info("Total extracted products: %s", len(all_products))

        df = process_products(all_products)

        csv_path, excel_path = export_products(df)

        logger.info("Scraping completed")
        logger.info("Unique products: %s", len(df))
        logger.info("CSV: %s", csv_path)
        logger.info("Excel: %s", excel_path)

    except Exception:
        logger.exception("Unexpected scraper error")

    finally:
        scraper.close()


if __name__ == "__main__":
    main()
