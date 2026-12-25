import logging
import re
from datetime import datetime
from typing import List, Dict
from urllib.parse import urljoin, urlparse, parse_qs

import requests
from bs4 import BeautifulSoup
from adobe_disconnect.dates import extract_persian_date, parse_persian_datetime

log = logging.getLogger("scraper")

VU_COURSE_LIST_URL = "https://vu.sbu.ac.ir/class/course.list.php"

def login_session(username: str, password: str, domain: str) -> requests.Session:
    """Create a session and login to the given LMS domain."""
    session = requests.Session()
    login_url = f"https://{domain}/login/index.php"

    # 1. Get login page, extract logintoken
    resp = session.get(login_url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    token_input = soup.find("input", {"name": "logintoken"})
    logintoken = token_input["value"] if token_input else ""

    # 2. Submit login form
    form_data = {
        "username": username,
        "password": password,
    }
    if logintoken:
        form_data["logintoken"] = logintoken

    resp = session.post(login_url, data=form_data)
    resp.raise_for_status()
    # Session cookies are now stored; we are logged in.
    return session


def fetch_full_name(domain: str, username: str, password: str) -> str:
    """Login and extract user's full name from dashboard."""
    session = login_session(username, password, domain)
    dash_url = f"https://{domain}/"
    resp = session.get(dash_url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    # First try: span.usertext.mr-1
    usertext = soup.select_one("span.usertext.mr-1")
    if not usertext:
        # fallback: longer selector
        usertext = soup.select_one("#action-menu-toggle-0 > span > span.usertext.mr-1")
    if not usertext:
        raise ValueError("Full name not found on the dashboard.")
    full_name = usertext.get_text(strip=True)
    log.info(f"Full name fetched: {full_name}")
    return full_name


def fetch_online_class_id(domain: str, username: str, password: str, course_page_id: int) -> int:
    """Login and find the online class ID from a course page."""
    session = login_session(username, password, domain)
    course_url = f"https://{domain}/course/view.php?id={course_page_id}"
    resp = session.get(course_url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    # Search for an <a> inside li.activity.onlineclass that links to mod/onlineclass/view.php?id=...
    a_tag = soup.select_one("li.activity.onlineclass a[href*='/mod/onlineclass/view.php?id=']")
    if not a_tag:
        raise ValueError("No online class activity found on the course page.")

    href = a_tag["href"]
    # href may be relative; parse it
    parsed = urlparse(href)
    if not parsed.netloc:
        # relative URL
        full_url = urljoin(course_url, href)
        parsed = urlparse(full_url)
    qs = parse_qs(parsed.query)
    online_class_id = int(qs["id"][0])
    log.info(f"Online class ID found: {online_class_id}")
    return online_class_id


def fetch_course_list(username: str) -> List[Dict[str, any]]:
    """Fetch the course list from VU for the given username.
    Returns a list of dicts with keys: code, name, domain, course_page_id.
    """
    log.info(f"Fetching course list for username={username}")
    resp = requests.post(VU_COURSE_LIST_URL, data={"username": username})
    if resp.status_code != 200:
        log.error(f"VU returned status {resp.status_code}")
        raise Exception(f"VU request failed with status {resp.status_code}")

    soup = BeautifulSoup(resp.text, "html.parser")
    courses = []
    for a_tag in soup.select("ul.list-group li.list-group-item a"):
        href = a_tag.get("href")
        if not href:
            continue
        full_text = a_tag.get_text(strip=True)
        # Extract code from parentheses
        match = re.search(r"\((\d+)\)", full_text)
        if not match:
            continue
        code = match.group(1)
        # Course name is everything before the first '('
        name = full_text.split("(")[0].strip()
        # Parse href
        parsed = urlparse(href)
        if not parsed.netloc:
            # relative URL – construct absolute (but VU usually gives absolute)
            # We need domain and course_page_id
            # href like "https://lms2.sbu.ac.ir/course/view.php?id=85706"
            pass
        domain = parsed.hostname or ""
        qs = parse_qs(parsed.query)
        course_page_id = int(qs.get("id", [0])[0])
        courses.append({
            "code": code,
            "name": name,
            "domain": domain,
            "course_page_id": course_page_id,
        })
    log.info(f"Fetched {len(courses)} courses for {username}")
    return courses


def fetch_recording_list(domain: str, username: str, password: str, online_class_id: int) -> List[Dict[str, any]]:
    """Login and fetch the list of recorded sessions for a given online class.
    Returns a list of dicts with keys: title, source_url, recording_date (datetime).
    """
    session = login_session(username, password, domain)
    recording_url = f"https://{domain}/mod/onlineclass/view.php?id={online_class_id}&action=recording.list"
    resp = session.get(recording_url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    recordings = []
    for li in soup.select("ul li a[href*='action=recording.view']"):
        href = li.get("href")
        if not href:
            continue
        abs_url = urljoin(recording_url, href)
        li_text = li.parent.get_text(separator=" ", strip=True)  # text of the <li>

        # Extract date
        date_str = ""
        try:
            date_str = extract_persian_date(li_text)
        except ValueError:
            date_str = ""
            log.debug(f"Could not extract date from '{li_text}'")

        recording_date = None
        if date_str:
            try:
                recording_date = parse_persian_datetime(date_str)
            except Exception as e:
                log.warning(f"Failed to parse date '{date_str}': {e}")

        # Extract title (everything before " - (سرور")
        title = li_text.split(" - (سرور")[0].strip()
        recordings.append({
            "title": title,
            "source_url": abs_url,
            "recording_date": recording_date,
            "persian_date_str": date_str,
        })
    log.info(f"Found {len(recordings)} recordings for online class {online_class_id}")
    return recordings
