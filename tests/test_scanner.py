from datetime import datetime

from bs4 import BeautifulSoup
from sqlalchemy import select

from adobe_disconnect.lms import client
from adobe_disconnect.lms.scanner import queue_recordings
from adobe_disconnect.storage.models import RecordedEpisode, RecUserCourse


async def test_order_and_deduplication(sessions):
    async with sessions() as session:
        assignment = RecUserCourse(rec_user_id=1, course_code="a")
        records = [
            dict(source_url=url, recording_date=date)
            for url, date in [
                ("b", datetime(2026, 1, 1, 10)),
                ("a", datetime(2026, 1, 1, 8)),
                ("b", datetime(2026, 1, 1, 10)),
                ("c", None),
            ]
        ]
        for _ in range(2):
            await queue_recordings(session, assignment, "Course", records)
        await queue_recordings(
            session,
            assignment,
            "Course",
            [dict(source_url="d", recording_date=datetime(2026, 1, 2))],
        )
        episodes = (
            await session.scalars(select(RecordedEpisode).order_by(RecordedEpisode.id))
        ).all()
        assert [(e.source_url, e.title) for e in episodes] == [
            ("c", "Course - Episode 1"),
            ("a", "Course - Episode 2-1"),
            ("b", "Course - Episode 2-2"),
            ("d", "Course - Episode 3"),
        ]


def test_recording_page(monkeypatch):
    soup = BeautifulSoup(
        '<ul><li><a href="?action=recording.view">Course</a> (۱۶ فروردین ۱۴۰۵، ۱:۳۶ عصر)</li></ul>',
        "html.parser",
    )
    monkeypatch.setattr(client, "_page", lambda *args: soup)
    (record,) = client.fetch_recording_list("lms1.sbu.ac.ir", "", "", 2)
    assert record["recording_date"] == datetime(2026, 4, 5, 13, 36)
    assert record["source_url"].startswith("https://lms1.sbu.ac.ir/")
