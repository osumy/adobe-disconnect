import base64
import mimetypes
import os
import uuid

import requests

from .endpoints import base_url, upload_base_url
from .enums import VideoCategory
from .videos import MyVideo


class UploadMixin:
    def __generate_unique_uuid(self, timeout: int = 10) -> str:
        """
        Generates a unique UUID that does not already exist on the server.

        :return: A unique UUID.
        """
        while True:
            new_uuid = str(uuid.uuid4())
            check_url = f"{upload_base_url}/chunks/{new_uuid}"
            response = self.session.head(check_url, timeout=timeout)

            if response.status_code == 404:
                return new_uuid

    def upload_video(
        self,
        video: str,
        title: str,
        category: VideoCategory,
        tag_list: list,
        comment: str = "yes",
        watermark: bool = True,
        inappropriate_child_content: bool = False,
        thumbnail: str = "",
        description: str = "",
        new_playlist: list = None,
        playlist_ids: list = None,
        retries: int = 6,
        timeout: int = 10,
    ) -> MyVideo:
        # Check if the file exists
        if not os.path.isfile(video):
            raise FileNotFoundError(f"The file at path {video} does not exist.")
        if thumbnail and not os.path.isfile(thumbnail):
            raise FileNotFoundError(f"The file at path {thumbnail} does not exist.")
        if not thumbnail:
            thumbnail = ""

        # Determine file MIME type
        mime_type = mimetypes.guess_type(video)[0] or "application/octet-stream"

        # Get upload URL from Aparat API
        json_data = {"uploadIds": [0], "upload_base_url": upload_base_url, "upload_cnt": 1}
        response = self.session.post(
            f"{base_url}/api/fa/v1/video/upload/upload_url", json=json_data, timeout=timeout
        )
        print("Upload URL Status:", response.status_code)
        print("Upload URL Response:", response.text)
        if not response.text.strip():
            raise Exception("Aparat upload_url returned an empty response. Session may be expired.")
        try:
            data = response.json()
        except Exception as e:
            raise Exception(f"Failed to parse upload_url response: {response.text}") from e

        if "data" not in data or len(data["data"]) == 0:
            raise Exception(f"Invalid upload_url response: {data}")

        size = os.path.getsize(video)
        headers = {"x-token": data["data"][0]["attributes"]["token"]}
        uploadId = data["data"][0]["attributes"]["uploadId"]
        uuid_ = self.__generate_unique_uuid(timeout)

        # Prepare files for upload
        files = {
            "qqpartindex": (None, "0"),
            "qqchunksize": (None, size),
            "qqpartbyteoffset": (None, "0"),
            "qqtotalfilesize": (None, size),
            "qqtype": (None, mime_type),
            "qquuid": (None, uuid_),
            "qqfilename": (None, video),
            "qqfilepath": (None, video),
            "qqtotalparts": (None, "1"),
            "qqfile": (video, open(video, "rb"), "application/octet-stream"),
        }

        # Upload video file
        response = requests.post(f"{upload_base_url}/upload", headers=headers, files=files)
        print("File Upload Status:", response.status_code)
        print("File Upload Response:", response.text)
        if not response.text.strip():
            raise Exception("File upload returned empty response")
        try:
            file_result = response.json()
        except Exception as e:
            raise Exception(f"Failed to parse file upload response: {response.text}") from e
        if not file_result.get("success"):
            raise Exception(f"File upload not successful: {file_result}")

        requests.post(f"{upload_base_url}/file/{uuid_}", timeout=timeout)
        chunk_data = {
            "qquuid": uuid_,
            "qqfilename": video,
            "qqtotalfilesize": size,
            "qqtotalparts": "1",
        }
        requests.post(
            f"{upload_base_url}/chunksdone", headers=headers, data=chunk_data, timeout=timeout
        )

        # Prepare thumbnail data if provided
        if thumbnail:
            with open(thumbnail, "rb") as file:
                image_content = file.read()
                image_base64 = base64.b64encode(image_content).decode("utf-8")
            thumbnail = f"data:image/jpeg;base64,{image_base64}"

        # Prepare JSON data for video metadata
        meta_json = {
            "uploadId": uploadId,
            "video": uuid_,
            "watermark": "1" if watermark else "0",
            "watermark_bool": watermark,
            "comment": comment,
            "kids_friendly": inappropriate_child_content,
            "title": title,
            "descr": description,
            "thumbnail": thumbnail,
            "tags": "-".join(tag_list),
            "category": category.value if type(category) == VideoCategory else category,
            "upload_base_url": upload_base_url,
            "new_playlist": new_playlist if new_playlist else [],
            "playlist_temp": "",
            "playlistid": playlist_ids if playlist_ids else [],
            "subtitle": [],
            "subtitle_temp": [],
            "publish_date": "",
            "video_pass": 0,
        }

        # Upload video metadata
        response = self.session.post(
            f"{base_url}/api/fa/v1/video/upload/upload/uploadId/{uploadId}",
            json=meta_json,
            timeout=timeout,
        )
        print("Meta Status Code:", response.status_code)
        print("Meta Response Text:", response.text)
        if not response.text.strip():
            raise Exception("Aparat metadata upload returned empty response")
        try:
            data = response.json()
        except Exception as e:
            raise Exception(f"Failed to parse metadata response: {response.text}") from e
        if "data" in data:
            return self.get_my_video(id=data["data"]["id"])
        else:
            raise ValueError(f"Unexpected metadata response: {data}")
