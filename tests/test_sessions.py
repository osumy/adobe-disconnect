import requests

from adobe_disconnect.platforms.aparat import Aparat, VideoCategory
from adobe_disconnect.platforms.cookies import cookie_path, load_cookies, save_cookies
from adobe_disconnect.platforms.namasha import Namasha


def test_cookies_preserve_scope(tmp_path):
    path = tmp_path / "session"
    first = requests.Session()
    first.cookies.set("name", "test", domain="example.org", path="/private", secure=True)
    save_cookies(first, path)
    second = requests.Session()
    assert load_cookies(second, path)
    cookie = next(iter(second.cookies))
    assert (cookie.domain, cookie.path, cookie.secure) == ("example.org", "/private", True)


def test_invalid_cache_and_account_isolation(tmp_path):
    path = tmp_path / "invalid"
    path.write_bytes(b"invalid")
    assert not load_cookies(requests.Session(), path)
    assert cookie_path("aparat", "../../name").parent.name == ".sessions"
    assert cookie_path("namasha", "a") != cookie_path("namasha", "b")


def test_clients_construct_offline(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert not Aparat().is_logged_in
    assert VideoCategory.EDUCATION
    Namasha("test", "dummy").close()
    assert not list(tmp_path.iterdir())
