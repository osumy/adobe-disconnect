"""Persist only HTTP cookies. Never deserialize executable session objects."""

import hashlib
import os
from http.cookiejar import LoadError, MozillaCookieJar
from pathlib import Path
from tempfile import NamedTemporaryFile


def cookie_path(platform: str, username: str) -> Path:
    key = hashlib.sha256(username.encode()).hexdigest()[:24]
    return Path(".sessions") / f"{platform}-{key}.txt"


def save_cookies(session, path: Path) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    jar = MozillaCookieJar()
    for cookie in session.cookies:
        jar.set_cookie(cookie)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        jar.save(str(temp), ignore_discard=True)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def load_cookies(session, path: Path) -> bool:
    jar = MozillaCookieJar(str(path))
    try:
        jar.load(ignore_discard=True)
    except (OSError, LoadError, ValueError, UnicodeError):
        return False
    session.cookies.update(jar)
    return bool(jar)
