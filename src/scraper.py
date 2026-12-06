
import logging
import time

import requests

from src.config import (
    REQUEST_DELAY,
    REQUEST_TIMEOUT,
    MAX_RETRIES,
    BACKOFF_FACTOR,
)

logger = logging.getLogger(__name__)


class ProductScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 "
                "(compatible; ProductDataScraper/1.0)"
            )
        })

    def fetch_page(self, url: str) -> bytes | None:
        for attempt in range(1, MAX_RETRIES + 2):
            try:
                logger.info(
                    "Requesting: %s | Attempt: %s",
                    url,
                    attempt,
                )

                response = self.session.get(
                    url,
                    timeout=REQUEST_TIMEOUT,
                )

                status_code = response.status_code

                # Повторяем запрос при 429 и 5xx
                if status_code == 429 or 500 <= status_code < 600:
                    if attempt <= MAX_RETRIES:
                        delay = BACKOFF_FACTOR * (2 ** (attempt - 1))

                        logger.warning(
                            "Retryable HTTP status %s | "
                            "Retrying in %s seconds | URL: %s",
                            status_code,
                            delay,
                            url,
                        )

                        time.sleep(delay)
                        continue

                    logger.error(
                        "Maximum retries reached | "
                        "HTTP status: %s | URL: %s",
                        status_code,
                        url,
                    )
                    return None

                response.raise_for_status()

                logger.info(
                    "Successfully fetched %s | Status: %s",
                    url,
                    status_code,
                )

                time.sleep(REQUEST_DELAY)
                return response.content

            except (
                requests.exceptions.Timeout,
                requests.exceptions.ConnectionError,
            ) as error:
                if attempt <= MAX_RETRIES:
                    delay = BACKOFF_FACTOR * (2 ** (attempt - 1))

                    logger.warning(
                        "Network error: %s | "
                        "Retrying in %s seconds | URL: %s",
                        error,
                        delay,
                        url,
                    )

                    time.sleep(delay)
                    continue

                logger.error(
                    "Maximum retries reached | URL: %s | Error: %s",
                    url,
                    error,
                )
                return None

            except requests.exceptions.HTTPError as error:
                logger.error(
                    "Non-retryable HTTP error | URL: %s | Error: %s",
                    url,
                    error,
                )
                return None

            except requests.exceptions.RequestException as error:
                logger.error(
                    "Request failed | URL: %s | Error: %s",
                    url,
                    error,
                )
                return None

        return None

    def close(self):
        self.session.close()
