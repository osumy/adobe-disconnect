from typing import Dict, Union

from .errors import LoginRequiredError


class User:
    """Aparat User Model

    Attributes:
        id (str): The unique identifier of the user.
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

        self.id = data["data"]["attributes"].get("id")
        self.hash_user_id = data["data"]["attributes"].get("hash_user_id")
        self.afcn = data["data"]["attributes"].get("afcn")
        self.username = data["data"]["attributes"].get("username")
        self.name = data["data"]["attributes"].get("name")
        self.pic_s = data["data"]["attributes"].get("pic_s")
        self.pic_m = data["data"]["attributes"].get("pic_m")
        self.pic_b = data["data"]["attributes"].get("pic_b")
        self.follower_cnt = data["data"]["attributes"].get("follower_cnt")
        self.follow_cnt = data["data"]["attributes"].get("follow_cnt")
        self.official = data["data"]["attributes"].get("official")
        self.url = data["data"]["attributes"].get("url")
        self.video_cnt = data["data"]["attributes"].get("video_cnt")
        self.cover_src = data["data"]["attributes"].get("cover_src")
        self.video_visit = data["data"]["attributes"].get("video_visit")
        self.priority = data["data"]["attributes"].get("priority")
        self.brand_priority = data["data"]["attributes"].get("brand_priority")
        self.description = data["data"]["attributes"].get("description")
        self.start_date = data["data"]["attributes"].get("start_date")
        self.start_date_jalali = data["data"]["attributes"].get("start_date_jalali")
        self.show_kids_friendly = data["data"]["attributes"].get("show_kids_friendly")
        self.banned = data["data"]["attributes"].get("banned")
        self.has_event = data["data"]["attributes"].get("has_event")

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
