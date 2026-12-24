import os

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


APP_URL = os.getenv("APP_URL", "http://localhost:8000")


def test_storefront_loads_products(browser):
    browser.get(APP_URL)
    WebDriverWait(browser, 20).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, ".product"))
    )
    assert browser.find_element(By.TAG_NAME, "h1").text == "Mini Shop"
    assert "Desk Lamp" in browser.page_source


def test_customer_can_place_order(browser):
    browser.get(APP_URL)
    button = WebDriverWait(browser, 20).until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, '.product button[data-product-id="1"]')
        )
    )
    button.click()
    message = WebDriverWait(browser, 20).until(
        EC.visibility_of_element_located((By.ID, "message"))
    )
    WebDriverWait(browser, 10).until(
        lambda driver: message.text.startswith("Order #")
    )
    assert "Desk Lamp" in message.text
