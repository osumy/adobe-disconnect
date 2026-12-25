from typing import Dict, Union

from .endpoints import base_url
from .errors import LoginRequiredError
from .videos import Video


class Playlist:
    """Aparat Playlist Model

    Attributes:
        id (int): The ID of the playlist.
        title (str): The title of the playlist.
        description (str): The description of the playlist.
        cnt (int): The count of videos in the playlist.
        big_poster (str): The URL of the big poster image.
        small_poster (str): The URL of the small poster image.
        uid (str): The unique identifier of the playlist.
        toggle_url (str): The URL for toggling the playlist state.
        publish_type (str): The publish type of the playlist.
        create_type (str): The creation type of the playlist.
        checked (bool): The checked status of the playlist.
        order (int): The order of the playlist.
        last_update (str): The last update timestamp of the playlist.
        isYours (bool): Flag indicating if the playlist belongs to the user.
        playlist_follow_link (str): The URL for following the playlist.
        playlist_follow_status (str): The follow status of the playlist.
        list_videos_playlist (list): The list of videos in the playlist.
        videos (list[Video]): The list of Video objects in the playlist.
    """

    def __init__(self, data: Dict[str, Union[str, int]], is_logged_in, session, timeout: int = 10):
        self.is_logged_in = is_logged_in
        self.session = session

        self.id = data["data"]["attributes"].get("id")
        self.title = data["data"]["attributes"].get("title")
        self.description = data["data"]["attributes"].get("description")
        self.cnt = data["data"]["attributes"].get("cnt")
        self.big_poster = data["data"]["attributes"].get("big_poster")
        self.small_poster = data["data"]["attributes"].get("small_poster")
        self.uid = data["data"]["attributes"].get("uid")
        self.toggle_url = data["data"]["attributes"].get("toggle_url")
        self.publish_type = data["data"]["attributes"].get("publish_type")
        self.create_type = data["data"]["attributes"].get("create_type")
        self.checked = data["data"]["attributes"].get("checked")
        self.order = data["data"]["attributes"].get("order")
        self.last_update = data["data"]["attributes"].get("last_update")
        self.isYours = data["data"]["attributes"].get("isYours")
        self.playlist_follow_link = data["data"]["attributes"].get("playlist_follow_link")
        self.playlist_follow_status = data["data"]["attributes"].get("playlist_follow_status")
        self.list_videos_playlist = data["data"]["attributes"].get("list_videos_playlist")

        videos_data = []
        for video in data["included"]:
            if video["type"] == "Video":
                response = self.session.get(
                    f"{base_url}/api/fa/v1/video/video/show/videohash/{video['attributes']['uid']}?pr=1&mf=1",
                    timeout=timeout,
                )
                data = response.json()

                if "meta" in data and "status" not in data["meta"]:
                    videos_data.append(Video(data, self.is_logged_in, self.session))
                else:
                    self.videos = {"data": video, "included": []}

        self.videos: list[Video] = videos_data

    def follow_playlist(self, timeout: int = 10) -> bool:
        """Follow the playlist.

        Args:
            timeout (int, optional): The timeout for the HTTP request (default is 10 seconds).

        Returns:
            bool: True if the playlist was successfully followed, False otherwise.

        Raises:
            LoginRequiredError: If the user is not logged in.
        """

        if not self.is_logged_in:
            raise LoginRequiredError()

        if self.playlist_follow_status == "no":
            response = self.session.get(f"{base_url}{self.playlist_follow_link}", timeout=timeout)
            data = response.json()

            if response.status_code == 200 and data["data"]["attributes"]["type"] == "success":
                self.playlist_follow_link = data["data"]["attributes"]["link"]
                self.playlist_follow_status = "yes"
                return True
        return False

    def unfollow_playlist(self, timeout: int = 10) -> bool:
        """Unfollow the playlist.

        Args:
            timeout (int, optional): The timeout for the HTTP request (default is 10 seconds).

        Returns:
            bool: True if the playlist was successfully unfollowed, False otherwise.

        Raises:
            LoginRequiredError: If the user is not logged in.
        """

        if not self.is_logged_in:
            raise LoginRequiredError()

        if self.playlist_follow_status == "yes":
            response = self.session.get(f"{base_url}{self.playlist_follow_link}", timeout=timeout)
            data = response.json()

            if response.status_code == 200 and data["data"]["attributes"]["type"] == "success":
                self.playlist_follow_link = data["data"]["attributes"]["link"]
                self.playlist_follow_status = "no"
                return True
        return False
