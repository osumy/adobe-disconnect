import re
from typing import Union

import requests

from .catalog import CatalogMixin
from .endpoints import base_url
from .errors import IncorrectPasswordError, LoginFailedError, UsernameNotFoundError
from .sessions import SessionMixin
from .upload import UploadMixin


class Aparat(CatalogMixin, UploadMixin, SessionMixin):
    """Aparat API Client

    Attributes:
        proxy (dict): The proxy dictionary, if used.
        session (requests.Session): The requests session object.
        is_logged_in (bool): Flag indicating if the client is logged in.
    """

    def __init__(self, proxy: Union[None, dict] = None):
        """Initialize Aparat API client.

        Args:
            proxy (dict, optional): The proxy configuration dictionary. Defaults to None.
                Example: {'http': 'http://proxy.example.com:8080', 'https': 'https://proxy.example.com:8080'}
        """

        self.session = requests.Session()
        self.is_logged_in = False
        self.proxy = proxy

        if self.proxy:
            self.session.proxies.update(self.proxy)

    def login(self, username: str, password: str = None, timeout: int = 10) -> bool:
        """
        Log in to the Aparat account. If a saved session exists and is valid, reuse it.
        Otherwise, perform a fresh login and save the session.
        """
        # 1. Try to load an existing session for this username
        if self.load_session(username, timeout):
            # Session loaded successfully and is still valid
            self.username = username
            self.is_logged_in = True
            return True

        # 2. No valid session found; need to perform a real login
        if password is None:
            raise ValueError("No saved session found, and password is required for login.")

        response = self.session.get(f"{base_url}/signin?callbackType=postmessage", timeout=timeout)
        guid = response.text.split('guid: "')[1].split('",')[0]

        json_data = {"guid": guid}
        response = self.session.post(
            f"{base_url}/api/fa/v1/user/Authenticate/auth?callbackType=postmessage",
            json=json_data,
            timeout=timeout,
        )
        data = response.json()
        temp_id = data["data"]["attributes"]["temp_id"]

        json_data = {"account": username, "temp_id": temp_id, "guid": guid}
        response = self.session.post(
            f"{base_url}/api/fa/v1/user/Authenticate/signin_step1?callbackType=postmessage",
            json=json_data,
            timeout=timeout,
        )
        if response.status_code == 200:
            data = response.json()
            temp_id = data["data"]["attributes"]["temp_id"]

            json_data = {
                "temp_id": temp_id,
                "account": username,
                "codepass_type": "pass",
                "code": password,
                "guid": guid,
            }
            response = self.session.post(
                f"{base_url}/api/fa/v1/user/Authenticate/signin_step2?callbackType=postmessage",
                json=json_data,
                timeout=timeout,
            )

            if response.status_code == 200:
                self.is_logged_in = True
                self.username = username
                # Save the fresh session for next time
                self.save_session()
                return True
            elif (
                response.status_code == 403
                and response.json()["errors"][0]["type_info"] == "get_max_tokens"
            ):
                url = base_url + response.json()["errors"][0]["uri"]
                params = {
                    "callbackType": "postmessage",
                    "guid": guid,
                }
                response = self.session.get(url, params=params, timeout=timeout).json()

                url = (
                    base_url
                    + response["data"]["attributes"]["data"][
                        list(response["data"]["attributes"]["data"].keys())[0]
                    ]["revoke_link"]
                )
                response = self.session.get(url, timeout=timeout)

                url = base_url + response.json()["data"]["attributes"]["uri"]
                params = {
                    "callbackType": "postmessage",
                    "guid": guid,
                }
                response = self.session.get(url, params=params, timeout=timeout)

                self.is_logged_in = True
                self.username = username
                self.save_session()
                return True
            elif response.status_code == 401:
                raise IncorrectPasswordError()
            else:
                raise LoginFailedError()
        elif response.status_code == 406:
            raise UsernameNotFoundError()
        else:
            raise LoginFailedError()

    def __get_guid(self, timeout: int = 10) -> str:
        """Fetch the GUID required for further authentication steps.
        Args:
            timeout (int, optional): The timeout for the HTTP request (default is 10 seconds).

        Returns:
            str: The GUID extracted from the response.
        """
        response = self.session.get(
            "https://www.aparat.com/signin?callbackType=postmessage", timeout=timeout
        )
        return response.text.split('guid: "')[1].split('",')[0]

    def __get_temp_id(self, guid: str, timeout: int = 10) -> str:
        """Fetch the temporary ID using the provided GUID.

        Args:
            guid (str): The GUID obtained from the initial request.
            timeout (int, optional): The timeout for the HTTP request (default is 10 seconds).

        Returns:
            str: The temporary ID extracted from the response.
        """
        json_data = {"guid": guid}
        response = self.session.post(
            "https://www.aparat.com/api/fa/v1/user/Authenticate/auth?callbackType=postmessage",
            json=json_data,
            timeout=timeout,
        )
        return response.json()["data"]["attributes"]["temp_id"]

    def signup_step1(self, account: str, timeout: int = 10) -> bool:
        """Perform the first step of the signup process.

        Args:
            account (str): The account identifier (email or phone number).
            timeout (int, optional): The timeout for the HTTP request (default is 10 seconds).

        Returns:
            bool: True if the first step is successful, otherwise raises an exception.
        """
        guid = self.__get_guid(timeout)
        temp_id = self.__get_temp_id(guid, timeout)
        json_data = {"account": account, "temp_id": temp_id, "guid": guid}
        response = self.session.post(
            "https://www.aparat.com/api/fa/v1/user/Authenticate/signup_step1?callbackType=postmessage",
            json=json_data,
            timeout=timeout,
        )
        if response.status_code == 200:
            return True
        else:
            data = response.json()
            raise ValueError(data)

    def signup_step2(self, url: str, account: str, password: str, timeout: int = 10) -> bool:
        """Perform the second step of the signup process using the verification link.

        Args:
            url (str): The URL or email text containing the signup confirmation link.
            account (str): The account identifier (email or phone number).
            password (str): The password for the new account.
            timeout (int, optional): The timeout for the HTTP request (default is 10 seconds).

        Returns:
            bool: True if the signup process is successful, otherwise raises an exception.
        """
        pattern = r'http://email\.aparat\.com/ls/click\?upn=u001\.[^\s\]\)"\']+'
        match = re.search(pattern, url)

        if match:
            url = match.group()
        else:
            raise ValueError("No matching link found.")

        response = self.session.get(url, timeout=timeout)
        guid = response.text.split('guid: "')[1].split('",')[0]
        additionalget = response.text.split('additionalGet: "')[1].split('",')[0]
        code = response.text.split("?code=")[1].split("&account=")[0]

        json_data = {"type": "email", "code": code, "account": account, "guid": guid}
        response = self.session.post(
            f"https://www.aparat.com/api/fa/v1/user/Authenticate/signup_step2{additionalget}",
            json=json_data,
            timeout=timeout,
        ).json()

        temp_id = response["data"]["attributes"]["temp_id"]
        json_data = {
            "type": "email",
            "code": code,
            "account": account,
            "pass": password,
            "temp_id": temp_id,
            "guid": guid,
        }
        response = self.session.post(
            f"https://www.aparat.com/api/fa/v1/user/Authenticate/signup_step2{additionalget}",
            json=json_data,
            timeout=timeout,
        )
        self.is_logged_in = True
        self.username = account
        return True
