"""
Namasha API Client
==================
A Python module for interacting with Namasha video platform.
Provides functionality for:
- User authentication
- Video upload and publishing
- Playlist creation and management

Usage:
    from adobe_disconnect.platforms.namasha import Namasha

    client = Namasha("username", "password")
    playlist_id = client.create_playlist("Data Science Episodes")
    video_id, video_url = client.upload_video(
        "episode1.mp4",
        title="Data Science - Episode 1",
        description="Introduction",
        category_id=9,
        playlist_ids=[playlist_id]
    )
"""

import requests
import pickle
import os
import re
import random
import string
import time
from bs4 import BeautifulSoup


class Namasha:
    """A client for the Namasha video platform."""

    LOGIN_URL = "https://account.namasha.com/login?service=namasha.com&returnurl=https%3a%2f%2fwww.namasha.com%2flogin"
    UPLOAD_PAGE_URL = "https://www.namasha.com/upload"
    INIT_UPLOAD_URL = "https://www.namasha.com/initialUploadInfo"
    ADD_PLAYLIST_URL = "https://www.namasha.com/addPlaylist"
    SESSION_FILE = "namasha_session.pkl"

    def __init__(self, username=None, password=None, session_file=None):
        """
        Initialize the client. If username and password are provided, login
        will be attempted automatically. Otherwise, a cached session will be
        used if available.

        Args:
            username (str, optional): Namasha username.
            password (str, optional): Namasha password.
            session_file (str, optional): Path to session cache file.
        """
        self.username = username
        self.password = password
        self.session_file = session_file or self.SESSION_FILE
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        })
        self._csrf_token = None

        # Try to load a cached session
        if not self._load_session() and username and password:
            self.login()

    def _save_session(self):
        """Save the current session to a file."""
        with open(self.session_file, 'wb') as f:
            pickle.dump(self.session, f)

    def _load_session(self):
        """Load a cached session from file. Returns True if a valid session was loaded."""
        if not os.path.exists(self.session_file):
            return False
        with open(self.session_file, 'rb') as f:
            self.session = pickle.load(f)
        if self._is_logged_in():
            return True
        # Session expired – create a new one
        self.session = requests.Session()
        self.session.headers.update(self.session.headers)  # copy headers from fresh session
        return False

    def _is_logged_in(self):
        """Check if the current session is still valid."""
        resp = self.session.get(self.UPLOAD_PAGE_URL, allow_redirects=False)
        if resp.status_code in (301, 302) and 'login' in resp.headers.get('Location', '').lower():
            return False
        return True

    def login(self, force=False):
        """
        Log in to Namasha. If the session is already valid and `force` is False,
        this method does nothing.

        Args:
            force (bool): Force re-login even if already logged in.
        """
        if not force and self._is_logged_in():
            return
        if not self.username or not self.password:
            raise ValueError("Username and password are required for login.")

        # Step 1: Get the login page (sets anti-forgery cookie)
        self.session.get(self.LOGIN_URL)

        anti_forgery = self.session.cookies.get('.__bsau', domain='account.namasha.com')
        data = {
            "UserName": self.username,
            "Password": self.password
        }
        if anti_forgery:
            data["__RequestVerificationToken"] = anti_forgery

        # Step 2: POST login credentials
        resp = self.session.post(self.LOGIN_URL, data=data, allow_redirects=False)

        # Step 3: Handle possible JavaScript redirect
        if resp.status_code in (301, 302):
            self.session.get(resp.headers['Location'])
        else:
            soup = BeautifulSoup(resp.text, 'html.parser')
            script_tag = soup.find('script', string=re.compile(r'document\.location\.href'))
            if script_tag:
                match = re.search(r"document\.location\.href\s*=\s*'([^']+)'", script_tag.string)
                if match:
                    js_url = match.group(1)
                    if js_url.startswith('/'):
                        js_url = 'https://www.namasha.com' + js_url
                    self.session.get(js_url)

        # Verify login
        if not self._is_logged_in():
            raise Exception("Login failed – check your credentials.")
        self._save_session()

    def _fetch_csrf_token(self):
        """Retrieve the anti-forgery token from the upload page."""
        resp = self.session.get(self.UPLOAD_PAGE_URL)
        soup = BeautifulSoup(resp.text, 'html.parser')
        token_input = soup.find('input', {'name': '__RequestVerificationToken'})
        if token_input:
            self._csrf_token = token_input['value']
        else:
            match = re.search(r'name="__RequestVerificationToken"[^>]+value="([^"]+)"', resp.text)
            if match:
                self._csrf_token = match.group(1)
            else:
                raise Exception("Could not find CSRF token on upload page.")
        return self._csrf_token

    @property
    def csrf_token(self):
        """The current CSRF token (lazy-loaded)."""
        if self._csrf_token is None:
            self._fetch_csrf_token()
        return self._csrf_token

    def _random_connection_id(self, length=11):
        """Generate a random connection ID similar to the browser's."""
        chars = string.ascii_lowercase + string.digits
        return random.choice(string.ascii_lowercase) + ''.join(random.choices(chars, k=length - 1))

    def create_playlist(self, name):
        """
        Create a new playlist.

        Args:
            name (str): Playlist name.

        Returns:
            str: The ID of the newly created playlist.
        """
        self.login()  # ensure logged in
        data = {
            "__RequestVerificationToken": self.csrf_token,
            "Name": name
        }
        resp = self.session.post(self.ADD_PLAYLIST_URL, data=data)
        result = resp.json()
        if not result.get("success"):
            raise Exception(f"Playlist creation failed: {result}")

        # Extract playlist ID from returned HTML
        match = re.search(r'data-id="(\d+)"', result["playlist"])
        if not match:
            raise Exception("Could not parse playlist ID from response.")
        return match.group(1)

    def upload_video(self, file_path, title, description="", tags="", category_id=9,
                     allow_comment=True, allow_download=True, allow_embed=True,
                     vr360=False, playlist_ids=None, subtitle=""):
        """
        Upload a video file and publish it.

        Args:
            file_path (str): Path to the video file.
            title (str): Video title.
            description (str): Video description.
            tags (str): Comma-separated tags.
            category_id (int): Category ID (e.g., 9 for Education).
            allow_comment (bool): Allow comments on the video.
            allow_download (bool): Allow downloads.
            allow_embed (bool): Allow embedding.
            vr360 (bool): Mark as 360° video.
            playlist_ids (list[str], optional): List of playlist IDs to add the video to.
            subtitle (str): Subtitle content (unused for now).

        Returns:
            tuple: (video_id (int), video_url (str))
        """
        self.login()  # ensure logged in
        token = self.csrf_token

        # 1. Get upload info
        params = {
            "uploadId": "",
            "connectionId": self._random_connection_id(),
            "requestId": "1",
            "_": str(int(time.time() * 1000))
        }
        r = self.session.get(self.INIT_UPLOAD_URL, params=params)
        init = r.json()
        if init["status"] != "Ready":
            raise Exception(f"Upload service not ready: {init}")

        upload_url = init["uploadUrl"]
        upload_id = init["uploadId"]
        domain = init["domain"]
        server_num = re.search(r'//s(\d+)\.', domain).group(1)
        publish_url = f"https://s{server_num}.namasha.com/publishVideo?uploadId={upload_id}"

        # 2. Upload file
        file_name = os.path.basename(file_path)
        with open(file_path, 'rb') as f:
            files = {"File": (file_name, f, "video/mp4")}
            data = {"__RequestVerificationToken": token}
            upload_resp = self.session.post(upload_url, files=files, data=data)
            if upload_resp.status_code != 200:
                raise Exception(f"File upload failed (HTTP {upload_resp.status_code})")

        # 3. Publish video
        publish_data = [
            ("__RequestVerificationToken", token),
            ("Title", title),
            ("Description", description),
            ("Tags", tags),
            ("CategoryId", str(category_id)),
            ("Subtitle", subtitle),
            ("AllowComment", str(allow_comment).lower()),
            ("AllowDownload", str(allow_download).lower()),
            ("AllowEmbed", str(allow_embed).lower()),
            ("Vr360", str(vr360).lower()),
            ("PreviewId", f"{upload_id}-1")
        ]
        if playlist_ids:
            for pid in playlist_ids:
                publish_data.append(("PlaylistsId", pid))

        pub_resp = self.session.post(publish_url, data=publish_data)
        pub_result = pub_resp.json()
        if not pub_result.get("success"):
            raise Exception(f"Publish failed: {pub_result}")

        self._save_session()
        return pub_result["videoId"], pub_result["videoUrl"]

    def close(self):
        """Persist the session and close any resources (non-destructive)."""
        self._save_session()

    def logout(self):
        """
        Log out from Namasha and delete the cached session file.

        This sends GET requests to the logout URLs (which return 302 redirects)
        and removes the local session cache so that future instances will perform
        a fresh login.
        """
        try:
            self.session.get("https://www.namasha.com/logout")
        except requests.RequestException:
            pass  # ignore network errors during logout

        try:
            self.session.get("https://account.namasha.com/logout?service=namasha.com")
        except requests.RequestException:
            pass

        # Delete the session cache file
        #if os.path.exists(self.session_file):
        #    os.remove(self.session_file)

        # Reset internal state
        self._csrf_token = None
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        })
