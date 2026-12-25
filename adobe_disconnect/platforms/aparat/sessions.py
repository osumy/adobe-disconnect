import requests

from adobe_disconnect.platforms.cookies import cookie_path, load_cookies, save_cookies

from .endpoints import base_url
from .errors import LoginRequiredError


class SessionMixin:
    def logout(self) -> None:
        if self.is_logged_in:
            cookie_path("aparat", self.username).unlink(missing_ok=True)
        self.session.cookies.clear()
        self.is_logged_in = False

    def save_session(self) -> None:
        if not self.is_logged_in:
            raise LoginRequiredError()
        save_cookies(self.session, cookie_path("aparat", self.username))

    def load_session(self, username: str, timeout: int = 10) -> bool:
        self.session.cookies.clear()
        self.is_logged_in = False
        if not load_cookies(self.session, cookie_path("aparat", username)):
            return False
        response = self.session.get(f"{base_url}/api/fa/v1/user/user/information", timeout=timeout)
        if response.status_code != 200:
            self.session.cookies.clear()
            return False
        self.is_logged_in = True
        self.username = username
        return True

    def get_AuthV1(self) -> str:
        """
        Get the AuthV1 cookie.

        Raises:
            LoginRequiredError: If the client is not logged in.

        Returns:
            str: The value of the AuthV1 cookie.
        """
        if not self.is_logged_in:
            raise LoginRequiredError()

        return self.session.cookies.get("AuthV1")

    def load_AuthV1(self, AuthV1: str, timeout: int = 10) -> bool:
        """
        Load the AuthV1 cookie.

        Args:
            AuthV1 (str): The value of the AuthV1 cookie.
            timeout (int, optional): The timeout for the server request. Defaults to 10 seconds.

        Returns:
            bool: `True` if the cookie is loaded successfully, otherwise `False`.
        """
        cookies = {"AuthV1": AuthV1}

        response = requests.get(
            f"{base_url}/api/fa/v1/user/user/information", cookies=cookies, timeout=timeout
        )
        data = response.json()
        if response.status_code == 200:
            self.session.cookies.set("AuthV1", AuthV1, domain=".aparat.com")
            self.is_logged_in = True
            self.username = (
                data["data"]["attributes"]["email"]
                if data["data"]["attributes"]["has_email"]
                else data["data"]["attributes"]["username"]
            )
            return True
        else:
            return False
