from unittest.mock import Mock

from adobe_disconnect.storage.models import Course, RecordedEpisode, RecUserCourse
from adobe_disconnect.upload import publish


async def test_retry_reuses_playlist_and_does_not_duplicate_upload(sessions, tmp_path, monkeypatch):
    path = tmp_path / "saved.mp4"
    path.write_bytes(b"recording")
    client = Mock()
    client.create_playlist.return_value = "52"
    client.upload_video.side_effect = [OSError(), (1, "url")]
    async with sessions() as session:
        course = Course(code="a", domain="lms", course_page_id=1, name="course")
        assignment = RecUserCourse(course_code="a", rec_user_id=1)
        episode = RecordedEpisode(
            course_code="a",
            rec_user_id=1,
            episode_number=1,
            source_url="url",
            status="recorded",
            file_path=str(path),
        )
        session.add_all([course, assignment, episode])
        await session.commit()
        assert not await publish(session, episode, client)
        assert episode.status == "failed" and episode.retry_count_upload == 1
        assert await publish(session, episode, client)
        assert not await publish(session, episode, client)
        assert episode.status == "uploaded" and episode.last_error is None
        client.create_playlist.assert_called_once_with("course")
        assert client.upload_video.call_count == 2
        assert client.upload_video.call_args.kwargs["playlist_ids"] == [52]
