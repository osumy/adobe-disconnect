from typing import Dict, Union

from .endpoints import base_url
from .errors import LoginRequiredError


class Comment:
    """Aparat Comment Model.

    This class represents a comment on an Aparat video and provides methods
    to interact with the comment, such as liking, unliking, deleting, reporting,
    replying, and retrieving replies.

    Attributes:
        id (str): Comment ID.
        body (str): Content of the comment.
        reply (str): Reply content if the comment is a reply to another comment.
        sdate (str): Submission date of the comment.
        sdate_timediff (str): Time difference since the comment was submitted.
        sdate_gregorian (str): Gregorian submission date of the comment.
        replyAction (str): Action link to reply to the comment.
        replyDelete (str): Action link to delete a reply to the comment.
        text (str): Text content of the comment.
        type (str): Type of the comment.
        approve_link_text (str): Text of the approval link.
        approve_link_href (str): Href of the approval link.
        approved (str): Approval status of the comment.
        approve_raw (str): Raw approval status of the comment.
        isYours (bool): Indicates if the comment is made by the logged-in user.
        deleted (bool): Indicates if the comment is deleted.
        like_cnt (int): Number of likes for the comment.
        reply_cnt (int): Number of replies to the comment.
        mentioned_user_id (str): ID of the mentioned user in the comment.
        mentioned_name (str): Name of the mentioned user in the comment.
        need_approve (bool): Indicates if the comment needs approval.
        spam (bool): Indicates if the comment is marked as spam.
        is_pinned (bool): Indicates if the comment is pinned.
    """

    def __init__(self, data: Dict[str, Union[str, int]], uid: int, is_logged_in: bool, session):
        """
        Initialize a Comment object.

        :param data: Dictionary containing comment data.
        :param uid: UID of the associated video.
        :param is_logged_in: Boolean indicating whether the user is logged in.
        :param session: Session object for making HTTP requests.
        """
        self.uid = uid
        self.data = data
        self.session = session
        self.is_logged_in = is_logged_in

        self.id = data.get("id")
        self.body = data.get("body")
        self.reply = data.get("reply")
        self.sdate = data.get("sdate")
        self.sdate_timediff = data.get("sdate_timediff")
        self.sdate_gregorian = data.get("sdate_gregorian")
        self.replyAction = data.get("replyAction")
        self.replyDelete = data.get("replyDelete")
        self.text = data.get("text")
        self.type = data.get("type")
        self.approve_link_text = data.get("approve_link_text")
        self.approve_link_href = data.get("approve_link_href")
        self.approved = data.get("approved")
        self.approve_raw = data.get("approve_raw")
        self.isYours = data.get("isYours")
        self.deleted = data.get("deleted")
        self.like_cnt = data.get("like_cnt")
        self.reply_cnt = data.get("reply_cnt")
        self.mentioned_user_id = data.get("mentioned_user_id")
        self.mentioned_name = data.get("mentioned_name")
        self.need_approve = data.get("need_approve")
        self.spam = data.get("spam")
        self.is_pinned = data.get("is_pinned")

    def like(self, timeout: int = 10) -> bool:
        """
        Like the comment.

        :param timeout: Timeout for the HTTP request (default is 10 seconds).
        :return: True if the comment is successfully liked, False otherwise.
        """

        if self.data["like"]["status"] == "unlike":
            response = self.session.get(self.data["like"]["link"], timeout=timeout)
            if response.status_code == 200:
                return True
        return False

    def unlike(self, timeout: int = 10) -> bool:
        """
        Unlike the comment.

        :param timeout: Timeout for the HTTP request (default is 10 seconds).
        :return: True if the comment is successfully unliked, False otherwise.
        """

        if self.data["like"]["status"] == "like":
            response = self.session.get(self.data["like"]["link"], timeout=timeout)
            if response.status_code == 200:
                return True
        return False

    def delete(self, timeout: int = 10) -> bool:
        """
        Delete the comment.

        :param timeout: Timeout for the HTTP request (default is 10 seconds).
        :return: True if the comment is successfully deleted, False otherwise.

        Raises:
            LoginRequiredError: If the user is not logged in.
            ValueError: If the comment does not have a delete URL.
        """

        if not self.is_logged_in:
            raise LoginRequiredError()

        if not self.data["delete_url"]:
            raise ValueError("This comment does not have a delete URL.")

        response = self.session.get(self.data["delete_url"], timeout=timeout)
        data = response.json()
        if (
            response.status_code == 200
            and data["data"]
            and data["data"]["attributes"]["type"] == "success"
        ):
            return True
        else:
            return False

    def report(self, timeout: int = 10) -> bool:
        """
        Report the comment.

        :param timeout: Timeout for the HTTP request (default is 10 seconds).
        :return: True if the comment is successfully reported, False otherwise.

        Raises:
            ValueError: If the comment does not have a report URL.
        """

        if not self.data["report_url"]:
            raise ValueError("This comment does not have a report URL.")

        response = self.session.get(self.data["report_url"], timeout=timeout)
        data = response.json()
        if response.status_code == 200 and data["data"] and data["data"]["type"] == "success":
            return True
        else:
            return False

    def reply_to_comment(self, body: str, timeout: int = 10) -> bool:
        """
        Reply to the comment.

        :param body: The content of the reply.
        :param timeout: Timeout for the HTTP request (default is 10 seconds).
        :return: True if the reply is successfully posted, False otherwise.
        """

        if not self.is_logged_in:
            raise LoginRequiredError()

        json_data = {"comment_id": self.id, "body": body}

        response = self.session.post(
            f"{base_url}/api/fa/v1/video/comment/reply_v2/videohash/{self.uid}",
            json=json_data,
            timeout=timeout,
        )
        data = response.json()
        if response.status_code == 200 and data["data"] and data["data"]["type"] == "success":
            return True
        else:
            return False

    def get_replies(self, timeout: int = 10) -> Union[Dict[str, Union[str, int]], bool]:
        """
        Get replies to the comment.

        :param timeout: Timeout for the HTTP request (default is 10 seconds).
        :return: A dictionary containing reply data if replies exist, an empty list if there are no replies,
                 or False if an error occurs.
        """

        response = self.session.get(
            f"{base_url}/api/fa/v1/video/comment/list_replies/comment_id/{self.id}/videohash/{self.uid}",
            timeout=timeout,
        )
        data = response.json()
        if response.status_code == 200:
            if data["data"]:
                return data["data"]
            else:
                return []
        else:
            return False
