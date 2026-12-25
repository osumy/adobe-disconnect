from unittest.mock import Mock

from requests_toolbelt import MultipartEncoder

from adobe_disconnect.platforms.aparat import Aparat, VideoCategory
from adobe_disconnect.platforms.namasha import Namasha


def test_namasha_streams_file_and_preserves_playlists(tmp_path):
    path = tmp_path / "video.mp4"
    path.write_bytes(b"sample-data")
    client = Namasha(session_file=tmp_path / "session")
    client.login = Mock()
    client._csrf_token = "test"
    client.session = Mock()
    client.session.get.return_value.json.return_value = {
        "status": "Ready",
        "uploadUrl": "https://s1.namasha.com/upload",
        "uploadId": "1",
        "domain": "https://s1.namasha.com",
    }

    def post(url, data, **kwargs):
        if isinstance(data, MultipartEncoder):
            assert b"sample-data" in data.read()
            return Mock(status_code=200)
        assert [v for k, v in data if k == "PlaylistsId"] == [5, 6]
        response = Mock()
        response.json.return_value = {"success": True, "videoId": 1, "videoUrl": "link"}
        return response

    client.session.post.side_effect = post
    assert client.upload_video(path, "title", playlist_ids=[5, 6]) == (1, "link")
    assert client.session.post.call_count == 2


def test_aparat_streams_without_local_directory(tmp_path):
    path = tmp_path / "video.mp4"
    path.write_bytes(b"sample-data")
    client = Aparat()
    client.session = Mock()
    client.session.head.return_value.status_code = 404
    client.get_my_video = Mock(return_value="published")

    def post(url, **kwargs):
        response = Mock()
        if url.endswith("/upload_url"):
            response.json.return_value = {
                "data": [{"attributes": {"token": "test", "uploadId": 1}}]
            }
        elif url.endswith("/upload"):
            body = kwargs["data"].read()
            assert b"sample-data" in body and str(tmp_path).encode() not in body
            response.json.return_value = {"success": True}
        else:
            response.json.return_value = {"data": {"id": 2}}
        return response

    client.session.post.side_effect = post
    assert client.upload_video(str(path), "test", VideoCategory.EDUCATION, []) == "published"
