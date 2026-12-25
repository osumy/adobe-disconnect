import logging
import re
from urllib.parse import parse_qs, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from adobe_disconnect.dates import extract_persian_date, parse_persian_datetime

log = logging.getLogger("scraper")

VU_COURSE_LIST_URL = "https://vu.sbu.ac.ir/class/course.list.php"


def _page(domain: str, username: str, password: str, url: str) -> BeautifulSoup:
    if not domain.endswith(".sbu.ac.ir") or not re.fullmatch(r"[a-zA-Z0-9.-]+", domain):
        raise ValueError("Unexpected LMS host")
    with requests.Session() as session:
        login_url = f"https://{domain}/login/index.php"
        form = session.get(login_url, timeout=30)
        form.raise_for_status()
        token = BeautifulSoup(form.text, "html.parser").select_one("input[name=logintoken]")
        data = {"username": username, "password": password}
        if token:
            data["logintoken"] = token.get("value", "")
        session.post(login_url, data=data, timeout=30).raise_for_status()
        page = session.get(url, timeout=30)
        page.raise_for_status()
        return BeautifulSoup(page.text, "html.parser")


def fetch_full_name(domain: str, username: str, password: str) -> str:
    page = _page(domain, username, password, f"https://{domain}/")
    name = page.select_one("span.usertext")
    if not name:
        raise ValueError("Full name not found on dashboard")
    return name.get_text(strip=True)


def fetch_online_class_id(domain: str, username: str, password: str, course_page_id: int) -> int:
    url = f"https://{domain}/course/view.php?id={course_page_id}"
    page = _page(domain, username, password, url)
    link = page.select_one("li.activity.onlineclass a[href*='/mod/onlineclass/view.php?id=']")
    if not link:
        raise ValueError("No online class found")
    return int(parse_qs(urlparse(link["href"]).query)["id"][0])


def fetch_course_list(username: str) -> list[dict]:
    response = requests.post(VU_COURSE_LIST_URL, data={"username": username}, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    courses = []
    for link in soup.select("ul.list-group li.list-group-item a[href]"):
        text = link.get_text(strip=True)
        match = re.search(r"\((\d+)\)", text)
        url = urlparse(urljoin(VU_COURSE_LIST_URL, link["href"]))
        page_id = parse_qs(url.query).get("id", [""])[0]
        if not match or not page_id.isdecimal() or not (url.hostname or "").endswith(".sbu.ac.ir"):
            continue
        courses.append(
            dict(
                code=match[1],
                name=text.split("(")[0].strip(),
                domain=url.hostname,
                course_page_id=int(page_id),
            )
        )
    return courses


def fetch_recording_list(
    domain: str, username: str, password: str, online_class_id: int
) -> list[dict]:
    recording_url = (
        f"https://{domain}/mod/onlineclass/view.php?id={online_class_id}&action=recording.list"
    )
    soup = _page(domain, username, password, recording_url)
    recordings = []
    for li in soup.select("ul li a[href*='action=recording.view']"):
        href = li.get("href")
        if not href:
            continue
        abs_url = urljoin(recording_url, href)
        if urlparse(abs_url).hostname != domain:
            continue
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
            except ValueError as e:
                log.warning(f"Failed to parse date '{date_str}': {e}")

        # The LMS appends a server label after the recording title.
        title = li_text.split(" - (سرور")[0].strip()
        recordings.append(
            {
                "title": title,
                "source_url": abs_url,
                "recording_date": recording_date,
                "persian_date_str": date_str,
            }
        )
    log.info(f"Found {len(recordings)} recordings for online class {online_class_id}")
    return recordings
