import os
import pickle

import requests

from .endpoints import base_url
from .errors import LoginRequiredError


class SessionMixin:
    def logout(self) -> None:
        """
        Log out from the Aparat account.
        """
        self.session = requests.Session()
        self.is_logged_in = False

    def save_session(self) -> None:
        """Save the session object to a file named after the username."""
        if not self.is_logged_in:
            raise LoginRequiredError()

        filename = f"{self.username}_session.pkl"  # Use .pkl extension for clarity
        with open(filename, "wb") as file:
            pickle.dump(self.session, file)

    def load_session(self, username: str, timeout: int = 10) -> bool:
        """
        Load the session object from a file.
        Returns True if successful and session is still valid.
        """
        filename = f"{username}_session.pkl"
        if not os.path.exists(filename):
            return False

        try:
            with open(filename, "rb") as file:
                loaded_session = pickle.load(file)

            # Test if the session is still alive
            response = loaded_session.get(
                f"{base_url}/api/fa/v1/user/user/information", timeout=timeout
            )
            if response.status_code == 200:
                self.session = loaded_session
                self.is_logged_in = True
                self.username = username
                return True
        except Exception as e:
            print(f"Session load failed: {e}")

        # If we get here, session was invalid or file corrupt; delete the file
        try:
            os.remove(filename)
        except OSError:
            pass
        return False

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
            self.session.cookies.set("AuthV1", AuthV1)
            self.is_logged_in = True
            self.username = (
                data["data"]["attributes"]["email"]
                if data["data"]["attributes"]["has_email"]
                else data["data"]["attributes"]["username"]
            )
            return True
        else:
            return False
