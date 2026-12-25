from pathlib import Path
from types import SimpleNamespace

import pytest

from adobe_disconnect.recording import worker
from adobe_disconnect.recording.control import RecorderControl
from adobe_disconnect.storage.models import RecordedEpisode


def test_skip_then_resume():
    from threading import Event

    control = RecorderControl()
    control.current = Event()
    control.stop()
    control.resume()
    assert not control.paused and control.current.is_set()
    control.current = Event()
    assert not control.current.is_set()


@pytest.mark.parametrize(
    "outcome,status", [("stop", "pending"), ("success", "recorded"), ("error", "failed")]
)
async def test_file_replacement(sessions, monkeypatch, tmp_path, outcome, status):
    monkeypatch.setattr(worker.config, "FILES_PATH", str(tmp_path))

    def capture(output_file, stop, **kwargs):
        Path(output_file).write_bytes(b"new")
        if outcome == "error":
            raise RuntimeError("error")
        if outcome == "stop":
            worker.control.skip()
        return True

    monkeypatch.setattr(worker, "record_episode", capture)
    async with sessions() as session:
        episode = RecordedEpisode(
            course_code="a", rec_user_id=1, episode_number=1, source_url="url"
        )
        session.add(episode)
        await session.commit()
        path = tmp_path / f"{episode.id}.mp4"
        path.write_bytes(b"old")
        await worker.record(
            session,
            episode,
            SimpleNamespace(domain="lms"),
            SimpleNamespace(username="", password=""),
            SimpleNamespace(recording_config=None),
        )
        assert episode.status == status
        assert path.read_bytes() == (b"new" if status == "recorded" else b"old")
        assert list(tmp_path.iterdir()) == [path]
