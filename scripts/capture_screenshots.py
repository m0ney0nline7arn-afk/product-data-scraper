"""Снимки интерфейса на временной демонстрационной базе. Требуется Selenium."""

import argparse
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parents[1]
PAGES = (
    ("Обзор", "01_overview.png"),
    ("Товары", "02_products.png"),
    ("Сбор данных", "03_collection.png"),
    ("Сравнение цен", "04_comparison.png"),
    ("История цен", "05_price_history.png"),
    ("Изменения", "06_changes.png"),
    ("Отчёты", "07_reports.png"),
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser-binary", help="Путь к Chrome, Chromium или Brave")
    parser.add_argument("--driver", help="Путь к ChromeDriver при ручной установке")
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "screenshots")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pds-screenshots-") as temporary:
        root = Path(temporary)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = dict(os.environ, PDS_DATABASE=str(root / "real.sqlite3"),
                   PDS_DEMO_DATABASE=str(root / "demo.sqlite3"))
        url = f"http://127.0.0.1:{port}"
        with (root / "streamlit.log").open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                [sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless=true",
                 "--server.address=127.0.0.1", f"--server.port={port}"],
                cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
            )
            driver = None
            try:
                for _ in range(150):
                    if process.poll() is not None:
                        raise RuntimeError("Streamlit завершился при запуске")
                    try:
                        with urllib.request.urlopen(url + "/_stcore/health", timeout=1):
                            break
                    except OSError:
                        time.sleep(0.2)
                else:
                    raise RuntimeError("Streamlit не запустился вовремя")
                options = webdriver.ChromeOptions()
                options.add_argument("--headless=new")
                options.add_argument("--window-size=1600,1200")
                if args.browser_binary:
                    options.binary_location = args.browser_binary
                service = Service(executable_path=args.driver) if args.driver else Service()
                driver = webdriver.Chrome(service=service, options=options)
                driver.get(url)
                wait = WebDriverWait(driver, 60)
                for page, filename in PAGES:
                    if page != "Обзор":
                        label = wait.until(lambda d: d.find_element(
                            By.XPATH, f"//section[@data-testid='stSidebar']//label[.//*[normalize-space(text())='{page}']]"
                        ))
                        label.click()
                    wait.until(lambda d: any(
                        e.is_displayed() and e.text == page
                        for e in d.find_elements(By.CSS_SELECTOR, "main h2")
                    ))
                    wait.until(lambda d: not d.find_elements(By.CSS_SELECTOR, "[data-testid='stStatusWidget']"))
                    if page in ("Сравнение цен", "История цен"):
                        product = wait.until(lambda d: d.find_element(
                            By.CSS_SELECTOR, "main [data-testid='stSelectbox'] input"
                        ))
                        product.click()
                        driver.switch_to.active_element.send_keys("DEMO-002")
                        wait.until(lambda d: d.find_element(
                            By.XPATH, "//*[@role='option' and contains(., 'DEMO-002')]"
                        )).click()
                        wait.until(lambda d: not d.find_elements(By.CSS_SELECTOR, "[data-testid='stStatusWidget']"))
                    if page in ("Обзор", "История цен"):
                        wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, ".js-plotly-plot"))
                    time.sleep(1)
                    if not driver.save_screenshot(str(args.output / filename)):
                        raise RuntimeError(f"Не удалось сохранить {filename}")
                    print(filename)
            finally:
                if driver:
                    driver.quit()
                process.terminate()
                process.wait(timeout=15)


if __name__ == "__main__":
    main()
