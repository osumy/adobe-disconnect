import os
from typing import Dict, Union

from tqdm import tqdm

from .comments import Comment
from .endpoints import base_url
from .enums import ReportReason
from .errors import LoginRequiredError, ResolutionError


class MyVideo:
    """Aparat MyVideo Model

    Attributes:
        id (str): The unique identifier of the user.
        uid (str): The unique identifier of the video.
        hash_user_id (str): The hashed identifier of the user.
        afcn (str): The user's name in a format suitable for related publications.
        username (str): The username of the user.
        name (str): The name of the user.
        pic_s (str): The URL of the small profile picture of the user.
        pic_m (str): The URL of the medium profile picture of the user.
        pic_b (str): The URL of the large profile picture of the user.
        follower_cnt (int): The number of followers of the user.
        follow_cnt (int): The number of users that the user follows.
        official (str): The official status of the user.
        url (str): The URL of the user's profile.
        video_cnt (int): The number of videos uploaded by the user.
        cover_src (str): The URL of the user's cover image.
        video_visit (int): The number of visits to the user's videos.
        priority (str): The priority of the user.
        brand_priority (str): The brand priority of the user.
        description (str): The description of the user.
        start_date (str): The start date of the user's activity.
        start_date_jalali (str): The start date of the user's activity in the Jalali calendar.
        show_kids_friendly (str): The display of a suitable label for children.
        banned (str): The banned status of the user.
        has_event (str): The event status of the user.
    """

    def __init__(self, data: Dict[str, Union[str, int]], is_logged_in, session):
        self.data = data
        self.session = session
        self.is_logged_in = is_logged_in

        self.id = data["attributes"].get("id")
        self.uid = data["attributes"].get("uid")
        self.hash_user_id = data["attributes"].get("hash_user_id")
        self.afcn = data["attributes"].get("afcn")
        self.username = data["attributes"].get("username")
        self.name = data["attributes"].get("name")
        self.pic_s = data["attributes"].get("pic_s")
        self.pic_m = data["attributes"].get("pic_m")
        self.pic_b = data["attributes"].get("pic_b")
        self.follower_cnt = data["attributes"].get("follower_cnt")
        self.follow_cnt = data["attributes"].get("follow_cnt")
        self.official = data["attributes"].get("official")
        self.url = data["attributes"].get("url")
        self.video_cnt = data["attributes"].get("video_cnt")
        self.cover_src = data["attributes"].get("cover_src")
        self.video_visit = data["attributes"].get("video_visit")
        self.priority = data["attributes"].get("priority")
        self.brand_priority = data["attributes"].get("brand_priority")
        self.description = data["attributes"].get("description")
        self.start_date = data["attributes"].get("start_date")
        self.start_date_jalali = data["attributes"].get("start_date_jalali")
        self.show_kids_friendly = data["attributes"].get("show_kids_friendly")
        self.banned = data["attributes"].get("banned")
        self.has_event = data["attributes"].get("has_event")

    def delete(self, timeout: int = 10) -> bool:
        """
        Deletes the video.

        This method deletes a video by sending an HTTP GET request to the appropriate delete URL.
        The method checks if the user is logged in and if the delete URL is available.

        Args:
            timeout (int, optional): The timeout for the HTTP request in seconds. Defaults to 10.

        Returns:
            bool: True if the video is successfully deleted, False otherwise.

        Raises:
            LoginRequiredError: If the user is not logged in.
            ValueError: If neither 'share_delete_url' nor 'delete_url' is available.
        """

        if not self.is_logged_in:
            raise LoginRequiredError()

        url = (
            self.data["attributes"].get("share_delete_url")
            if self.data["attributes"].get("share_delete_url")
            else self.data["attributes"].get("delete_url")
        )

        if not url:
            raise ValueError("delete_url does not exist.")

        response = self.session.get(base_url + url, timeout=timeout)
        if response.status_code == 200:
            return True
        return False


class Video:
    """Aparat Video Model

    Attributes:
        id (int): The ID of the video.
        title (str): The title of the video.
        description (str): The description of the video.
        uid (str): The UID of the video.
        visit_cnt (int): The visit count of the video.
        visit_cnt_non_formatted (int): The non-formatted visit count of the video.
        like_cnt_non_formatted (int): The non-formatted like count of the video.
        big_poster (str): The URL of the big poster of the video.
        medium_poster (str): The URL of the medium poster of the video.
        small_poster (str): The URL of the small poster of the video.
        duration (str): The duration of the video.
        meta_duration (str): The meta duration of the video.
        date_exact (str): The exact date of the video.
        sdate (str): The sdate of the video.
        sdate_timediff (int): The time difference of the video.
        sdate_real (str): The real sdate of the video.
        deleted (str): The deleted status of the video.
        mdate (str): The mdate of the video.
        file_link_all (List[Dict[str, Union[str, List[str]]]]): List of dictionaries containing file links and their details.
        file_link (str): The file link of the video.
        hls_link (str): The HLS link of the video.
        can_download (bool): The download status of the video.
        tags (str): The tags of the video.
        tags_str (str): The string representation of tags of the video.
        tags_fa (List[str]): The Persian tags of the video.
        frame_src (str): The frame source of the video.
        category (str): The category of the video.
        _360d (str): The 360d status of the video.
        comment_enable (str): The comment enable status of the video.
        official (str): The official status of the video.
        extra_data (str): The extra data of the video.
        content_type (str): The content type of the video.
        file_hash (str): The file hash of the video.
        isCompany (str): The company status of the video.
        isAbroad (str): The abroad status of the video.
        kids_friendly (str): The kids friendly status of the video.
        owner_username (str): The owner's username of the video.
        max_width (str): The maximum width of the video.
        max_height (str): The maximum height of the video.
    """

    def __init__(self, data: Dict[str, Union[str, int]], is_logged_in, session):
        self.data = data
        self.is_logged_in = is_logged_in
        self.session = session

        self.id = data["data"]["attributes"].get("id")
        self.title = data["data"]["attributes"].get("title")
        self.description = data["data"]["attributes"].get("description")
        self.uid = data["data"]["attributes"].get("uid")
        self.visit_cnt = data["data"]["attributes"].get("visit_cnt")
        self.visit_cnt_non_formatted = data["data"]["attributes"].get("visit_cnt_non_formatted")
        self.like_cnt_non_formatted = data["data"]["attributes"].get("like_cnt_non_formatted")
        self.big_poster = data["data"]["attributes"].get("big_poster")
        self.medium_poster = data["data"]["attributes"].get("medium_poster")
        self.small_poster = data["data"]["attributes"].get("small_poster")
        self.duration = data["data"]["attributes"].get("duration")
        self.meta_duration = data["data"]["attributes"].get("meta_duration")
        self.date_exact = data["data"]["attributes"].get("date_exact")
        self.sdate = data["data"]["attributes"].get("sdate")
        self.sdate_timediff = data["data"]["attributes"].get("sdate_timediff")
        self.sdate_real = data["data"]["attributes"].get("sdate_real")
        self.deleted = data["data"]["attributes"].get("deleted")
        self.mdate = data["data"]["attributes"].get("mdate")
        self.file_link_all = data["data"]["attributes"].get("file_link_all")
        self.file_link = data["data"]["attributes"].get("file_link")
        self.hls_link = data["data"]["attributes"].get("hls_link")
        self.can_download = data["data"]["attributes"].get("can_download")
        self.tags = data["data"]["attributes"].get("tags")
        self.tags_str = data["data"]["attributes"].get("tags_str")
        self.tags_fa = data["data"]["attributes"].get("tags_fa")
        self.frame_src = data["data"]["attributes"].get("frame_src")
        self.category = data["data"]["attributes"].get("category")
        self._360d = data["data"]["attributes"].get("360d")
        self.comment_enable = data["data"]["attributes"].get("comment_enable")
        self.official = data["data"]["attributes"].get("official")
        self.extra_data = data["data"]["attributes"].get("extra_data")
        self.content_type = data["data"]["attributes"].get("content_type")
        self.file_hash = data["data"]["attributes"].get("file_hash")
        self.isCompany = data["data"]["attributes"].get("isCompany")
        self.isAbroad = data["data"]["attributes"].get("isAbroad")
        self.kids_friendly = data["data"]["attributes"].get("kids_friendly")
        self.owner_username = data["data"]["attributes"].get("owner_username")
        self.max_width = data["data"]["attributes"].get("max_width")
        self.max_height = data["data"]["attributes"].get("max_height")

    def send_comment(self, comment: str, timeout: int = 10) -> Comment:
        """Send a comment for this video.

        Args:
            comment (str): The comment to be sent.
            timeout (int, optional): The timeout for the HTTP request (default is 10 seconds).

        Returns:
            Comment: A Comment object representing the sent comment.

        Raises:
            LoginRequiredError: If the user is not logged in.
            ValueError: If the video does not have a comment link or if comments are disabled for the video.
        """

        if not self.is_logged_in:
            raise LoginRequiredError()

        if not self.data["data"]["attributes"].get("commentSendLink"):
            raise ValueError("This video does not have a comment link.")

        if self.data["data"]["attributes"]["comment_enable"] not in ["yes", "approve"]:
            raise ValueError("Comments are disabled for this video.")

        data = {"commentbody": comment}
        response = self.session.post(self.data["data"]["attributes"]["commentSendLink"], data=data)

        data = response.json()
        if (
            "data" in data
            and data["data"]["attributes"]["type"] == "success"
            and data["data"]["id"]
        ):
            response = self.session.get(
                f"{base_url}/api/fa/v1/video/comment/list/videohash/{self.uid}?perpage=100",
                timeout=timeout,
            )
            comment_id = data["data"]["id"]
            if response.status_code == 200:
                data = response.json()
                for comment in data["data"]:
                    if str(comment["id"]) == str(comment_id):
                        return Comment(
                            comment["attributes"], self.uid, self.is_logged_in, self.session
                        )
                while "links" in data and "more" in data["links"] and data["links"]["more"]:
                    response = self.session.get(
                        f"{data['links']['more']}&perpage=100", timeout=timeout
                    )
                    data = None
                    if response.status_code == 200:
                        data = response.json()
                        for comment in data["data"]:
                            if str(comment["id"]) == str(comment_id):
                                return Comment(
                                    comment["attributes"], self.uid, self.is_logged_in, self.session
                                )
        else:
            raise ValueError(data)

    def like(self, timeout: int = 10) -> bool:
        """
        Like a video.

        :param timeout: The timeout for the HTTP request (default is 10 seconds).
        :return: True if the video is successfully liked, False otherwise.
        """

        for item in self.data["included"]:
            if "type" in item and item["type"] == "Like":
                if item["attributes"]["status"] == "unlike":
                    response = self.session.get(item["attributes"]["link"], timeout=timeout)
                    if response.status_code == 200:
                        return True
        return False

    def unlike(self, timeout: int = 10) -> bool:
        """
        Unlike a video.

        :param timeout: The timeout for the HTTP request (default is 10 seconds).
        :return: True if the video is successfully liked, False otherwise.
        """

        for item in self.data["included"]:
            if "type" in item and item["type"] == "Like":
                if item["attributes"]["status"] == "like":
                    response = self.session.get(item["attributes"]["link"], timeout=timeout)
                    if response.status_code == 200:
                        return True
        return False

    def download(
        self,
        resolution: str = None,
        download_highest_resolution: bool = None,
        path: str = None,
        show_progress_bar: bool = True,
    ) -> str:
        """
        Download the video with the specified resolution.

        Args:
            resolution (str, optional): The desired video resolution (e.g., '144p', '720p').
            download_highest_resolution (bool, optional): If True, download the highest available resolution.
            path (str, optional): The path where the video will be saved. Defaults to the video's name.
            show_progress_bar (bool, optional): If True, show the download progress bar. Defaults to True.

        Raises:
            ValueError: If neither `resolution` nor `download_highest_resolution` is specified.
            ResolutionError: If the specified video resolution is not found.

        Returns:
            str: The path where the downloaded video is saved.
        """
        url = None
        if not resolution and not download_highest_resolution:
            raise ValueError(
                "Either 'resolution' or 'download_highest_resolution' must be specified."
            )

        elif download_highest_resolution:
            url = self.data["data"]["attributes"]["file_link_all"][-1]["urls"][0]

        else:
            for link in self.data["data"]["attributes"]["file_link_all"]:
                if link["profile"] == resolution:
                    url = link["urls"][0]
                    break

        if not url:
            raise ResolutionError()

        path = path if path else url.split("/")[-1].split("?")[0]

        if path.endswith(os.sep) or os.path.isdir(path):
            file_path = os.path.join(path, url.split("/")[-1].split("?")[0])
        elif os.path.isfile(path) or "." in os.path.basename(path):
            file_path = path
        else:
            file_path = url.split("/")[-1].split("?")[0]

        with self.session.get(url, stream=True, timeout=(15, 120)) as r:
            r.raise_for_status()
            total_size = int(r.headers.get("Content-Length", 0))
            chunk_size = 1024 * 1024  # 1 MB
            with open(file_path, "wb") as f:
                if show_progress_bar:
                    pbar = tqdm(
                        total=total_size,
                        unit="B",
                        unit_scale=True,
                        desc=os.path.basename(file_path),
                    )
                for chunk in r.iter_content(chunk_size=chunk_size):
                    if chunk:  # filter out keep-alive new chunks
                        f.write(chunk)
                        if show_progress_bar:
                            pbar.update(len(chunk))
                if show_progress_bar:
                    pbar.close()

        return file_path

    def report(
        self,
        reason: ReportReason,
        main_time: str = "",
        main_time1: str = "",
        main_time2: str = "",
        body: str = None,
        timeout: int = 10,
    ) -> Union[str, bool]:
        """
        Report the video for a specified reason.

        Args:
            reason (str, optional): The reason for reporting the video.
            main_time (str, optional): The main time point of the issue in the video.
            main_time1 (str, optional): An additional time point of the issue in the video.
            main_time2 (str, optional): Another additional time point of the issue in the video.
            body (str, optional): Additional details about the report.

        Raises:
            LoginRequiredError: If the user is not logged in.
            ValueError: If the video is not reportable.

        Returns:
            Union[str, bool]: A success message if the report is successful, False otherwise.
        """
        if not self.is_logged_in:
            raise LoginRequiredError("User must be logged in to report a video.")

        if not self.data["data"]["attributes"]["is_reportable"]:
            raise ValueError("This video cannot be reported.")

        json_data = {
            "videoURL": f"{base_url}/v/{self.uid}",
            "reason": reason.value if isinstance(reason, ReportReason) else reason,
            "main_time": main_time,
            "main_time1": main_time1,
            "main_time2": main_time2,
        }

        if body:
            json_data["body"] = body

        response = self.session.post(
            f"{base_url}/api/fa/v1/video/video/report/videohash/{self.uid}",
            json=json_data,
            timeout=timeout,
        )
        data = response.json()

        try:
            if data["data"]["attributes"]["type"] == "success":
                return (
                    data["data"]["attributes"]["text"]
                    .split("<span>")[1]
                    .split("</span>")[0]
                    .strip()
                )
            else:
                return False
        except (KeyError, IndexError):
            return False

    def follow(self, toggle_push_notifications: bool = False, timeout: int = 10) -> bool:
        """
        Follow a user.

        :param toggle_push_notifications: A boolean indicating whether to toggle push notifications for the followed user.
        :param timeout: The timeout for the HTTP request (default is 10 seconds).
        :return: True if the user is successfully followed, False otherwise.
        """
        if not self.is_logged_in:
            raise LoginRequiredError()

        for item in self.data["included"]:
            if item["type"] == "Follow":
                if item["attributes"]["status"] == "unfollow":
                    response = self.session.get(item["attributes"]["link"], timeout=timeout)
                    if response.status_code == 200:
                        if toggle_push_notifications:
                            data = response.json()
                            self.session.get(
                                data["data"]["attributes"]["link_toggle_push_follow"],
                                timeout=timeout,
                            )
                        return True
        return False

    def unfollow(self, timeout: int = 10) -> bool:
        """
        Unfollow a user.

        :param timeout: The timeout for the HTTP request (default is 10 seconds).
        :return: True if the user is successfully followed, False otherwise.
        """
        if not self.is_logged_in:
            raise LoginRequiredError()

        for item in self.data["included"]:
            if item["type"] == "Follow":
                if item["attributes"]["status"] == "follow":
                    response = self.session.get(item["attributes"]["link"], timeout=timeout)
                    if response.status_code == 200:
                        return True
        return False

    def republish(self, timeout: int = 10) -> MyVideo:
        """
        republish video.

        :param timeout: The timeout for the HTTP request (default is 10 seconds).
        :return: True if the user is successfully followed, False otherwise.
        """
        if not self.is_logged_in:
            raise LoginRequiredError()

        if not self.data["data"]["attributes"].get("addToChannelLink"):
            raise ValueError("addToChannelLink does not exist.")

        response = self.session.get(
            base_url + self.data["data"]["attributes"]["addToChannelLink"], timeout=timeout
        )
        data = response.json()
        if response.status_code == 200 and "data" in data:
            return self.get_my_video(id=data["data"]["id"])
        else:
            raise ValueError(response.json())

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
