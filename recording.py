import logging
import os
import subprocess
import signal
import time
from datetime import datetime as dt
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

log = logging.getLogger("recording")

MAX_ATTEMPTS = 3
PLAY_BUTTON_WAIT = 180
PAGE_LOAD_TIMEOUT = 120  

def _start_xvfb(display=":99", resolution="1280x720"):
    subprocess.run(["pkill", "-f", f"Xvfb {display}"], stderr=subprocess.DEVNULL)
    time.sleep(1)
    proc = subprocess.Popen(["Xvfb", display, "-screen", "0", f"{resolution}x24"])
    time.sleep(2)
    return proc

def _start_pulse():
    subprocess.run(["pkill", "-f", "pulseaudio"], stderr=subprocess.DEVNULL)
    os.system("rm -rf /root/.config/pulse")
    subprocess.Popen(["pulseaudio", "-D", "--exit-idle-time=-1"])
    time.sleep(3)
    subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=VirtualAudio"])
    subprocess.run(["pactl", "set-default-sink", "VirtualAudio"])
    subprocess.run(["pactl", "set-default-source", "VirtualAudio.monitor"])

def _stop_pulse():
    subprocess.run(["pkill", "-f", "pulseaudio"])

def _kill_xvfb(display=":99"):
    subprocess.run(["pkill", "-f", f"Xvfb {display}"], stderr=subprocess.DEVNULL)

def _cleanup(driver, ffmpeg_proc, xvfb_proc, display):
    if driver:
        driver.quit()
    if ffmpeg_proc and ffmpeg_proc.poll() is None:
        ffmpeg_proc.kill()
    _stop_pulse()
    if xvfb_proc:
        xvfb_proc.terminate()
        try:
            xvfb_proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            xvfb_proc.kill()
    _kill_xvfb(display)

def _check_stop_flag():
    """Return True if the user has requested to stop recording."""
    return os.path.exists("/tmp/recording_stop_flag")

def record_episode(source_url: str, output_file: str, domain: str,
                   username: str, password: str,
                   resolution: str = "1280x720", framerate: int = 5,
                   crf: int = 30, audio_bitrate: str = "128k") -> bool:
    display = ":99"
    fallback_duration = 5500

    os.environ["DISPLAY"] = display

    xvfb_proc = _start_xvfb(display, resolution)
    _start_pulse()

    driver = None
    ffmpeg_proc = None
    debug_dir = os.path.join(os.path.dirname(output_file), "debug")
    os.makedirs(debug_dir, exist_ok=True)

    try:
        opts = Options()
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--kiosk")
        opts.add_argument(f"--window-size={resolution.replace('x',',')}")
        opts.add_argument("--disable-infobars")
        opts.add_argument("--ignore-certificate-errors")
        opts.add_argument("--autoplay-policy=no-user-gesture-required")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("useAutomationExtension", False)
        opts.add_experimental_option("prefs", {
            "credentials_enable_service": False,
            "profile.password_manager_enabled": False
        })

        driver = webdriver.Chrome(options=opts)

        # ---------- Step 1: Login to LMS ----------
        login_url = f"https://{domain}/login/index.php"
        driver.get(login_url)
        try:
            username_field = WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.NAME, "username"))
            )
            password_field = driver.find_element(By.NAME, "password")
            username_field.send_keys(username)
            password_field.send_keys(password)
            login_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], input[type='submit']")
            login_btn.click()
            log.info("Login form submitted")
        except TimeoutException:
            driver.save_screenshot(os.path.join(debug_dir, "login_page.png"))
            raise RuntimeError("Login page not loaded properly")

        # Wait for dashboard
        try:
            WebDriverWait(driver, 30).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "span.usertext.mr-1"))
            )
            log.info("Login successful")
        except TimeoutException:
            if "login" not in driver.current_url:
                log.info("Already logged in, no dashboard indicator found")
            else:
                driver.save_screenshot(os.path.join(debug_dir, "login_failed.png"))
                raise RuntimeError("Login failed")

        # ---------- Step 2: Open recording page (tolerant of timeout) ----------
        button_clicked = False
        driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT)

        for attempt in range(1, MAX_ATTEMPTS + 1):
            log.info(f"Attempt {attempt}/{MAX_ATTEMPTS}: loading recording page")
            try:
                driver.get(source_url)
            except TimeoutException:
                log.warning("Page load timed out – will try to use the partially loaded page")
                # Don't retry immediately; the page may already contain the iframe/button.
                # We'll fall through to the iframe/button check below.
            except WebDriverException as e:
                log.error(f"WebDriver error, retrying: {e}")
                time.sleep(3)
                continue

            # If we ended up on login page again, session expired – retry
            if "login" in driver.current_url:
                log.warning("Redirected to login page, retrying")
                time.sleep(3)
                continue

            # Switch to iframe (if exists)
            try:
                WebDriverWait(driver, 30).until(
                    EC.frame_to_be_available_and_switch_to_it((By.ID, "html-meeting-frame"))
                )
                log.info("Switched to recording iframe")
            except TimeoutException:
                log.warning("iframe not found, continuing in default content")
                # Take screenshot for debugging
                driver.save_screenshot(os.path.join(debug_dir, f"no_iframe_{attempt}.png"))

            # Wait for play button
            try:
                play_btn = WebDriverWait(driver, PLAY_BUTTON_WAIT).until(
                    EC.element_to_be_clickable((By.ID, "play-recording-shim-button"))
                )
                play_btn.click()
                log.info("Play button clicked successfully")
                button_clicked = True
                break
            except TimeoutException:
                log.warning("Play button not found on this attempt")
                driver.switch_to.default_content()
                # Continue loop – will navigate again (which now might work after the timeout)

        if not button_clicked:
            driver.save_screenshot(os.path.join(debug_dir, "play_button_failed.png"))
            raise RuntimeError("Could not start playback after all attempts")

        # ---------- Step 3: Classic view (optional) ----------
        try:
            driver.execute_script(
                'var btn = document.querySelector("#switch-to-classic-view-notifier_0");'
                'if(btn) btn.click();'
            )
            time.sleep(2)
        except Exception:
            pass

        # ---------- Step 4: Duration extraction ----------
        duration = fallback_duration
        try:
            time_elem = WebDriverWait(driver, 30).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div[class*='timeText']"))
            )
            for _ in range(15):
                raw = driver.execute_script("return arguments[0].textContent;", time_elem)
                if raw and "/" in raw:
                    total_str = raw.split("/")[1].strip()
                    if total_str not in ("00:00", "00:00:00"):
                        parts = total_str.split(":")
                        if len(parts) == 2:
                            duration = int(parts[0]) * 60 + int(parts[1])
                        elif len(parts) == 3:
                            duration = int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
                        duration += 10
                        break
                time.sleep(1)
        except Exception as e:
            log.warning(f"Duration extraction failed, using fallback: {e}")

        # Check stop flag before starting FFmpeg
        if _check_stop_flag():
            raise RuntimeError("Recording stopped by user")

        log.info(f"Recording for {duration} seconds")
        driver.switch_to.default_content()

        # ---------- Step 5: FFmpeg ----------
        ffmpeg_cmd = [
            "nice", "-n", "10",
            "ffmpeg", "-y",
            "-video_size", resolution,
            "-framerate", str(framerate),
            "-f", "x11grab",
            "-draw_mouse", "0",
            "-i", f"{display}.0",
            "-f", "pulse",
            "-ac", "2",
            "-i", "default",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", str(crf),
            "-c:a", "aac", "-b:a", audio_bitrate,
            output_file
        ]
        ffmpeg_proc = subprocess.Popen(ffmpeg_cmd)

        # Record with periodic stop checks
        elapsed = 0
        check_interval = 30  # check every 30 seconds
        stopped_by_user = False
        while elapsed < duration:
            if _check_stop_flag():
                log.info("Stop flag detected, terminating FFmpeg")
                stopped_by_user = True
                break
            sleep_time = min(check_interval, duration - elapsed)
            time.sleep(sleep_time)
            elapsed += sleep_time


        ffmpeg_proc.send_signal(signal.SIGINT)
        try:
            ffmpeg_proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            ffmpeg_proc.kill()

        if stopped_by_user:
            log.info("Recording was stopped by user")
            return False

        log.info(f"Recording saved to {output_file}")
        return True

    except Exception:
        log.exception("Recording failed")
        raise
    finally:
        _cleanup(driver=driver, ffmpeg_proc=ffmpeg_proc,
                 xvfb_proc=xvfb_proc, display=display)
