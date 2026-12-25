import base64
import mimetypes
import os
import uuid

from requests_toolbelt import MultipartEncoder

from .endpoints import base_url, upload_base_url
from .enums import VideoCategory
from .videos import MyVideo


class UploadMixin:
    def _reserve_upload_id(self, timeout: int, retries: int) -> str:
        """
        Generates a unique UUID that does not already exist on the server.

        :return: A unique UUID.
        """
        for _ in range(retries):
            new_uuid = str(uuid.uuid4())
            check_url = f"{upload_base_url}/chunks/{new_uuid}"
            response = self.session.head(check_url, timeout=timeout)

            if response.status_code == 404:
                return new_uuid
            response.raise_for_status()
        raise RuntimeError("Could not reserve a unique upload identifier")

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
        response.raise_for_status()
        if not response.text.strip():
            raise Exception("Aparat upload_url returned an empty response. Session may be expired.")
        try:
            data = response.json()
        except Exception as e:
            raise Exception("Failed to parse upload_url response") from e

        if "data" not in data or len(data["data"]) == 0:
            raise Exception("Invalid upload_url response")

        size = os.path.getsize(video)
        headers = {"x-token": data["data"][0]["attributes"]["token"]}
        upload_id = data["data"][0]["attributes"]["uploadId"]
        uuid_ = self._reserve_upload_id(timeout, retries)

        filename = os.path.basename(video)
        with open(video, "rb") as stream:
            body = MultipartEncoder(
                fields={
                    "qqpartindex": "0",
                    "qqchunksize": str(size),
                    "qqpartbyteoffset": "0",
                    "qqtotalfilesize": str(size),
                    "qqtype": mime_type,
                    "qquuid": uuid_,
                    "qqfilename": filename,
                    "qqfilepath": filename,
                    "qqtotalparts": "1",
                    "qqfile": (filename, stream, "application/octet-stream"),
                }
            )
            response = self.session.post(
                f"{upload_base_url}/upload",
                headers={**headers, "Content-Type": body.content_type},
                data=body,
                timeout=(timeout, 600),
            )
            response.raise_for_status()
            if not response.json().get("success"):
                raise RuntimeError("File upload failed")
        self.session.post(f"{upload_base_url}/file/{uuid_}", timeout=timeout)
        chunk_data = {
            "qquuid": uuid_,
            "qqfilename": filename,
            "qqtotalfilesize": size,
            "qqtotalparts": "1",
        }
        self.session.post(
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
            "uploadId": upload_id,
            "video": uuid_,
            "watermark": "1" if watermark else "0",
            "watermark_bool": watermark,
            "comment": comment,
            "kids_friendly": inappropriate_child_content,
            "title": title,
            "descr": description,
            "thumbnail": thumbnail,
            "tags": "-".join(tag_list),
            "category": category.value if isinstance(category, VideoCategory) else category,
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
            f"{base_url}/api/fa/v1/video/upload/upload/uploadId/{upload_id}",
            json=meta_json,
            timeout=timeout,
        )
        response.raise_for_status()
        if not response.text.strip():
            raise Exception("Aparat metadata upload returned empty response")
        try:
            data = response.json()
        except Exception as e:
            raise Exception("Failed to parse metadata response") from e
        if "data" in data:
            return self.get_my_video(id=data["data"]["id"])
        else:
            raise ValueError("Unexpected metadata response")
