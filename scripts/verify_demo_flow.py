"""Проверка сценария в браузере на временной базе. Требуется Selenium."""

import argparse
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from openpyxl import load_workbook
from selenium import webdriver
from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser-binary")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="pds-flow-") as directory:
        root = Path(directory)
        downloads = root / "downloads"
        downloads.mkdir()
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
                    raise RuntimeError("Streamlit не запустился")
                options = webdriver.ChromeOptions()
                if args.browser_binary:
                    options.binary_location = args.browser_binary
                options.add_argument("--headless=new")
                options.add_argument("--window-size=1600,1200")
                options.add_experimental_option("prefs", {
                    "download.default_directory": str(downloads), "download.prompt_for_download": False,
                })
                driver = webdriver.Chrome(options=options)
                wait = WebDriverWait(driver, 60, ignored_exceptions=(StaleElementReferenceException,))
                driver.get(url)

                def heading(name):
                    wait.until(lambda d: any(e.is_displayed() and e.text == name
                                             for e in d.find_elements(By.CSS_SELECTOR, "main h2")))

                def page(name):
                    wait.until(lambda d: d.find_element(By.XPATH,
                        f"//section[@data-testid='stSidebar']//label[.//*[normalize-space(text())='{name}']]")).click()
                    heading(name)

                def choose(locator, search, label):
                    wait.until(lambda d: d.find_element(*locator)).click()
                    driver.switch_to.active_element.send_keys(search)
                    wait.until(lambda d: d.find_element(
                        By.XPATH, f"//*[@role='option' and contains(., '{label}')]")).click()
                    driver.switch_to.active_element.send_keys(Keys.ESCAPE)

                heading("Обзор")
                print("Обзор открыт")
                page("Сбор данных")
                choose((By.CSS_SELECTOR, "main [data-testid='stMultiSelect'] input"), "DEMO-002", "DEMO-002")
                wait.until(lambda d: d.find_element(By.CSS_SELECTOR, "main h2")).click()
                boxes = wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, "main [data-testid='stSelectbox'] input"))
                boxes[-1].click()
                wait.until(lambda d: d.find_element(
                    By.XPATH, "//*[@role='option' and normalize-space(.)='Снижение цены']")).click()
                wait.until(lambda d: d.find_element(
                    By.XPATH, "//button[.//*[normalize-space(text())='Начать сбор']]")).click()
                wait.until(lambda d: any("Запуск" in e.text for e in d.find_elements(
                    By.CSS_SELECTOR, "[data-testid='stAlert']")))
                print("Сбор завершён")
                page("Сравнение цен")
                choose((By.CSS_SELECTOR, "main [data-testid='stSelectbox'] input"), "DEMO-002", "DEMO-002")
                wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, "main [data-testid='stDataFrame']"))
                print("Сравнение открыто")
                page("История цен")
                choose((By.CSS_SELECTOR, "main [data-testid='stSelectbox'] input"), "DEMO-002", "DEMO-002")
                wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, ".js-plotly-plot"))
                print("История открыта")
                page("Отчёты")
                wait.until(lambda d: d.find_element(
                    By.XPATH, "//button[.//*[normalize-space(text())='Скачать Excel']]")).click()
                files = wait.until(lambda d: list(downloads.glob("*.xlsx")))
                book = load_workbook(files[0], read_only=True, data_only=True)
                print("Excel скачан, строк с заголовком", book.active.max_row)
                book.close()
            finally:
                if driver:
                    driver.quit()
                process.terminate()
                process.wait(timeout=15)


if __name__ == "__main__":
    main()
