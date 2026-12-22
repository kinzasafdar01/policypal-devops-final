"""Selenium tests. Use --base-url to choose Docker Compose (8080) or Kubernetes (30080)."""
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def test_homepage_elements(browser, base_url):
    browser.get(base_url)
    assert "Your handbook" in browser.find_element(By.ID, "page-title").text
    assert browser.find_element(By.ID, "question").is_displayed()
    assert browser.find_element(By.ID, "ask-button").is_enabled()


def test_example_question(browser, base_url):
    browser.get(base_url)
    browser.find_element(By.CSS_SELECTOR, "[data-question]").click()
    assert "annual leave" in browser.find_element(By.ID, "question").get_attribute("value")


def test_blank_question_validation(browser, base_url):
    browser.get(base_url)
    browser.find_element(By.ID, "question").send_keys("   ")
    browser.find_element(By.ID, "ask-button").click()
    error = WebDriverWait(browser, 10).until(EC.visibility_of_element_located((By.ID, "error")))
    assert "Please enter a question" in error.text


def test_frontend_reaches_backend_api(browser, base_url):
    # The page calls /api/ready (nginx -> Flask -> PostgreSQL) and shows the result.
    browser.get(base_url)
    status = browser.find_element(By.ID, "document-status")
    WebDriverWait(browser, 20).until(lambda d: status.text != "Checking handbook…")
    assert status.text in ("Handbook ready to explore", "Handbook setup needed")


def test_handbook_link_goes_through_api(browser, base_url):
    browser.get(base_url)
    link = browser.find_element(By.CSS_SELECTOR, ".document-link")
    assert link.get_attribute("href").endswith("/api/handbook")


@pytest.mark.live
def test_real_rag_answer(browser, base_url):
    browser.get(base_url)
    browser.find_element(By.ID, "question").send_keys("How many days of annual leave are available?")
    browser.find_element(By.ID, "ask-button").click()
    WebDriverWait(browser, 120).until(lambda d: d.find_element(By.ID, "result").is_displayed() or d.find_element(By.ID, "error").is_displayed())
    assert not browser.find_element(By.ID, "error").is_displayed(), browser.find_element(By.ID, "error").text
    assert browser.find_element(By.ID, "answer").text.strip()
    sources = browser.find_elements(By.CSS_SELECTOR, ".source summary")
    assert any("Annual Leave" in source.text for source in sources)
    # We deliberately do not assert a specific generated sentence.

