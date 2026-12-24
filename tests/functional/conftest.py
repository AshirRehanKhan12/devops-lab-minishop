import os
import re
import time
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import WebDriverException


@pytest.fixture
def browser():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    command_executor = os.getenv(
        "SELENIUM_REMOTE_URL", "http://localhost:4444/wd/hub"
    )
    deadline = time.monotonic() + 60
    while True:
        try:
            driver = webdriver.Remote(
                command_executor=command_executor,
                options=options,
            )
            break
        except WebDriverException:
            if time.monotonic() >= deadline:
                raise
            time.sleep(2)
    driver.set_window_size(1280, 900)
    yield driver
    driver.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    driver = item.funcargs.get("browser")
    if driver is None:
        return
    screenshot_dir = Path("/reports/screenshots")
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    filename = re.sub(r"[^A-Za-z0-9_.-]", "_", item.nodeid) + ".png"
    driver.save_screenshot(str(screenshot_dir / filename))
