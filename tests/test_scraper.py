
from unittest.mock import Mock

import requests

from src.scraper import ProductScraper


def create_response(status_code=200, content=b"<html>OK</html>"):
    response = Mock()
    response.status_code = status_code
    response.content = content

    if status_code >= 400:
        response.raise_for_status.side_effect = requests.exceptions.HTTPError(
            f"HTTP {status_code}"
        )

    return response


def test_fetch_page_success(monkeypatch):
    monkeypatch.setattr("src.scraper.time.sleep", lambda _: None)

    scraper = ProductScraper()
    scraper.session.get = Mock(return_value=create_response())

    result = scraper.fetch_page("https://example.com")

    assert result == b"<html>OK</html>"
    assert scraper.session.get.call_count == 1

    scraper.close()


def test_fetch_page_retries_after_timeout(monkeypatch):
    monkeypatch.setattr("src.scraper.time.sleep", lambda _: None)

    scraper = ProductScraper()
    scraper.session.get = Mock(
        side_effect=[
            requests.exceptions.Timeout("Connection timeout"),
            create_response(),
        ]
    )

    result = scraper.fetch_page("https://example.com")

    assert result == b"<html>OK</html>"
    assert scraper.session.get.call_count == 2

    scraper.close()


def test_fetch_page_retries_after_429(monkeypatch):
    monkeypatch.setattr("src.scraper.time.sleep", lambda _: None)

    scraper = ProductScraper()
    scraper.session.get = Mock(
        side_effect=[
            create_response(status_code=429),
            create_response(),
        ]
    )

    result = scraper.fetch_page("https://example.com")

    assert result == b"<html>OK</html>"
    assert scraper.session.get.call_count == 2

    scraper.close()


def test_fetch_page_does_not_retry_404(monkeypatch):
    monkeypatch.setattr("src.scraper.time.sleep", lambda _: None)

    scraper = ProductScraper()
    scraper.session.get = Mock(
        return_value=create_response(status_code=404)
    )

    result = scraper.fetch_page("https://example.com")

    assert result is None
    assert scraper.session.get.call_count == 1

    scraper.close()
