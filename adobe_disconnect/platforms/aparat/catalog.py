from typing import Dict, Union

from .comments import Comment
from .endpoints import base_url
from .errors import LoginRequiredError, VideoNotFoundError
from .playlists import Playlist
from .users import User
from .videos import MyVideo, Video


class CatalogMixin:
    def get_me(self, timeout: int = 10) -> Union[Dict, None]:
        """
        Get information about the current user.

        :param timeout: The timeout for the HTTP request (default is 10 seconds).
        :return: A dictionary containing user information if successful, otherwise None.
        """

        if not self.is_logged_in:
            raise LoginRequiredError()

        response = self.session.get(f"{base_url}/api/fa/v1/user/user/information", timeout=timeout)
        if response.status_code == 200:
            data = response.json()
            return data["data"]
        return None

    def get_user(self, user_id: str, timeout: int = 10) -> User:
        """
        Get information about a user by their username.

        :param user_id: The username of the user.
        :param timeout: The timeout for the HTTP request (default is 10 seconds).
        :return: A dictionary containing user information if successful, otherwise None.
        """

        response = self.session.get(
            f"{base_url}/api/fa/v1/user/user/information/username/{user_id}", timeout=timeout
        )
        if response.status_code == 200:
            data = response.json()
            return User(data, self.is_logged_in, self.session)
        return None

    def get_my_videos(self, timeout: int = 10) -> list[MyVideo]:
        """
        Get my videos.

        This method retrieves the videos uploaded by the logged-in user by sending an HTTP GET request
        to the Aparat API. It returns a list of MyVideo objects representing the user's videos.

        Args:
            timeout (int, optional): The timeout for the HTTP request in seconds. Defaults to 10.

        Returns:
            list[MyVideo]: A list of MyVideo objects if successful, otherwise an empty list.

        Raises:
            LoginRequiredError: If the user is not logged in.
        """

        if not self.is_logged_in:
            raise LoginRequiredError()

        response = self.session.get(f"{base_url}/api/fa/v1/user/video/videos", timeout=timeout)
        data = response.json()
        if response.status_code == 200 and "included" in data:
            return [MyVideo(video, self.is_logged_in, self.session) for video in data["included"]]
        return []

    def get_my_video(self, id: str = None, uid: str = None, timeout: int = 10) -> MyVideo:
        """
        Get a video by its ID or UID.

        Args:
            id (str, optional): The ID of the video.
            uid (str, optional): The UID of the video.
            timeout (int, optional): The timeout for the HTTP request (default is 10 seconds).

        Returns:
            MyVideo: The video object.

        Raises:
            ValueError: If neither id nor uid is provided.
        """
        if not self.is_logged_in:
            raise LoginRequiredError()

        if not id and not uid:
            raise ValueError("At least one of 'id' or 'uid' must be provided.")

        response = self.session.get(f"{base_url}/api/fa/v1/user/video/videos", timeout=timeout)
        data = response.json()
        if response.status_code == 200 and data.get("included"):
            for video in data["included"]:
                if id:
                    if str(video["id"]) == str(id):
                        return MyVideo(video, self.is_logged_in, self.session)
                elif uid:
                    if video["attributes"]["uid"] == uid:
                        return MyVideo(video, self.is_logged_in, self.session)
        return None

    def get_comment(self, uid: str, comment_id: str, timeout: int = 10) -> Comment:
        """
        Get information about a comment by their username.

        :param uid: The UID of the video.
        :param comment_id: The ID of the comment.
        :param timeout: The timeout for the HTTP request (default is 10 seconds).
        :return: A Comment object containing comment information if successful.
        :raises ValueError: If the comment is not found.
        """
        response = self.session.get(
            f"{base_url}/api/fa/v1/video/comment/list/videohash/{uid}?perpage=100", timeout=timeout
        )
        if response.status_code == 200:
            data = response.json()
            for comment in data["data"]:
                if comment["id"] == comment_id:
                    return Comment(comment["attributes"], uid, self.is_logged_in, self.session)
            while "links" in data and "more" in data["links"] and data["links"]["more"]:
                response = self.session.get(f"{data['links']['more']}&perpage=100", timeout=timeout)
                data = None
                if response.status_code == 200:
                    data = response.json()
                    for comment in data["data"]:
                        if comment["id"] == comment_id:
                            return Comment(
                                comment["attributes"], uid, self.is_logged_in, self.session
                            )
        raise ValueError("No comment found.")

    def notifications(self, timeout: int = 10) -> Union[Dict, None]:
        """
        Get notifications for the current user.

        :param timeout: The timeout for the HTTP request (default is 10 seconds).
        :return: A dictionary containing notifications if successful, otherwise None.
        """
        response = self.session.get(f"{base_url}/api/fa/v1/user/message/list", timeout=timeout)
        if response.status_code == 200:
            data = response.json()
            return data
        return None

    def dashboard(self, timeout: int = 10) -> Union[Dict, None]:
        """
        Get the dashboard for the current user.

        :param timeout: The timeout for the HTTP request (default is 10 seconds).
        :return: A dictionary containing the user's dashboard if successful, otherwise None.
        """
        response = self.session.get(
            f"{base_url}/api/fa/v1/user/dashboard/comments/list_type/all", timeout=timeout
        )
        if response.status_code == 200:
            data = response.json()
            return data
        return None

    def get_video(self, uid: str, timeout: int = 10) -> Video:
        """Get video details from Aparat.

        Args:
            uid (str): The video UID.
            timeout (int, optional): The timeout for the HTTP request (default is 10 seconds).

        Returns:
            Video: An instance of the Video class representing the video.

        Raises:
            VideoNotFoundError: If the requested video is not found.
        """
        response = self.session.get(
            f"{base_url}/api/fa/v1/video/video/show/videohash/{uid}?pr=1&mf=1", timeout=timeout
        )
        data = response.json()

        if "meta" in data and "status" not in data["meta"]:
            return Video(data, self.is_logged_in, self.session)
        else:
            raise VideoNotFoundError()

    def get_playlist(self, playlist_id: int, timeout: int = 10) -> Playlist:
        """Get playlist details from Aparat.

        Args:
            playlist_id (int): The ID of the playlist to retrieve.
            timeout (int, optional): The timeout for the request in seconds. Defaults to 10.

        Returns:
            Playlist: An instance of the Playlist class containing the details of the requested playlist.

        Raises:
            ValueError: If the playlist with the given ID is not found.

        Example:
            >>> client = Aparat()
            >>> playlist = client.get_playlist(12345)
            >>> print(playlist.title)
        """
        response = self.session.get(
            f"{base_url}/api/fa/v1/video/playlist/one/playlist_id/{playlist_id}", timeout=timeout
        )
        if response.status_code == 200:
            data = response.json()
            return Playlist(data, self.is_logged_in, self.session)
        else:
            raise ValueError("There is no playlist with this ID.")

    def get_my_playlists(self, timeout: int = 10) -> list:
        """
        Retrieve all playlists of the logged-in user.
        Returns a list of dicts with keys 'id' and 'title'.
        """
        if not self.is_logged_in:
            raise LoginRequiredError()

        url = f"{base_url}/api/fa/v1/user/playlist/list_category"
        response = self.session.get(url, timeout=timeout)
        data = response.json()

        playlists = []
        for item in data.get("data", []):
            attrs = item.get("attributes", {})
            pid = attrs.get("id")
            title = attrs.get("title")
            if pid and title:
                playlists.append({"id": int(pid), "title": title})
        return playlists
