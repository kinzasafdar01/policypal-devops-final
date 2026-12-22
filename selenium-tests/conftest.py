import os
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def pytest_addoption(parser):
    parser.addoption("--base-url", default=os.getenv("BASE_URL", "http://localhost:8080"))
    parser.addoption("--headed", action="store_true", help="Show the Chrome window")
    parser.addoption("--live", action="store_true", help="Enable tests that call real Gemini")


def pytest_collection_modifyitems(config, items):
    for item in items:
        if "live" in item.keywords and not config.getoption("--live"):
            item.add_marker(pytest.mark.skip(reason="Use --live to enable real API calls"))


@pytest.fixture
def base_url(request):
    return request.config.getoption("--base-url").rstrip("/")


@pytest.fixture
def browser(request):
    from selenium import webdriver
    options = webdriver.ChromeOptions()
    if not request.config.getoption("--headed"):
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,1100")
    if os.getenv("CHROME_BINARY"):
        options.binary_location = os.environ["CHROME_BINARY"]
    if os.getenv("CHROME_NO_SANDBOX") == "1":
        options.add_argument("--no-sandbox")
    from selenium.webdriver.chrome.service import Service
    service = Service(os.environ["CHROMEDRIVER"]) if os.getenv("CHROMEDRIVER") else Service()
    driver = webdriver.Chrome(service=service, options=options)  # Selenium Manager resolves the driver when not supplied.
    driver.set_page_load_timeout(45)
    yield driver
    Path("evidence").mkdir(exist_ok=True)
    driver.save_screenshot(f"evidence/{request.node.name}.png")
    driver.quit()

