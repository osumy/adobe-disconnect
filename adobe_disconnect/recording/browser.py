import logging

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

log = logging.getLogger(__name__)


def open_browser(resolution, env):
    options = Options()
    for arg in (
        "--disable-dev-shm-usage",
        "--kiosk",
        "--autoplay-policy=no-user-gesture-required",
        "--window-size=" + resolution.replace("x", ","),
    ):
        options.add_argument(arg)
    options.add_experimental_option(
        "prefs", {"credentials_enable_service": False, "profile.password_manager_enabled": False}
    )
    service = Service(env=env)
    return webdriver.Chrome(options=options, service=service)


def login(driver, domain, username, password):
    driver.set_page_load_timeout(120)
    driver.get(f"https://{domain}/login/index.php")
    WebDriverWait(driver, 20).until(
        EC.presence_of_element_located((By.NAME, "username"))
    ).send_keys(username)
    driver.find_element(By.NAME, "password").send_keys(password)
    driver.find_element(By.CSS_SELECTOR, "button[type='submit'], input[type='submit']").click()
    WebDriverWait(driver, 30).until(lambda browser: "login" not in browser.current_url)


def parse_duration(text: str) -> int:
    _, separator, total = text.partition("/")
    parts = total.strip().split(":")
    if not separator or len(parts) not in (2, 3) or not all(n.isdecimal() for n in parts):
        raise ValueError("Invalid playback duration")
    return sum(int(part) * 60**index for index, part in enumerate(reversed(parts)))


def play(driver, source_url, stop):
    for attempt in range(3):
        if stop.is_set():
            return 0
        try:
            driver.get(source_url)
        except TimeoutException:
            log.warning("Using partially loaded player page")
        except WebDriverException:
            continue
        try:
            WebDriverWait(driver, 30).until(
                EC.frame_to_be_available_and_switch_to_it((By.ID, "html-meeting-frame"))
            )
        except TimeoutException:
            log.info("Trying player outside the iframe")
        try:

            def play_button(browser):
                if stop.is_set():
                    raise InterruptedError
                return EC.element_to_be_clickable((By.ID, "play-recording-shim-button"))(browser)

            WebDriverWait(driver, 180).until(play_button).click()
            break
        except InterruptedError:
            return 0
        except TimeoutException:
            driver.switch_to.default_content()
    else:
        raise RuntimeError("Could not start playback")
    try:
        driver.execute_script(
            'document.querySelector("#switch-to-classic-view-notifier_0")?.click()'
        )

        def total_seconds(browser):
            if stop.is_set():
                return -1
            element = browser.find_element(By.CSS_SELECTOR, "div[class*='timeText']")
            try:
                return parse_duration(element.get_attribute("textContent") or "")
            except ValueError:
                return 0

        return WebDriverWait(driver, 30).until(total_seconds) + 10
    except WebDriverException:
        log.warning("Missing player duration, falling back to 5500 seconds")
        return 5500
