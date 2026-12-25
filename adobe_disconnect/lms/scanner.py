import asyncio
import logging
from datetime import datetime
from itertools import groupby

from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert

from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import Course, RecordedEpisode, RecUser, RecUserCourse

from .client import fetch_recording_list

log = logging.getLogger(__name__)


async def queue_recordings(session, assignment, prefix, recordings):
    """Deduplicate one LMS page, then number new recordings by day and time."""
    entries = {r["source_url"]: r for r in recordings}
    if not entries:
        return
    existing = await session.scalars(
        select(RecordedEpisode.source_url).where(RecordedEpisode.source_url.in_(entries.keys()))
    )
    for url in existing:
        entries.pop(url, None)
    if not entries:
        return
    last = await session.scalar(
        select(func.max(RecordedEpisode.episode_number)).where(
            RecordedEpisode.course_code == assignment.course_code,
            RecordedEpisode.rec_user_id == assignment.rec_user_id,
        )
    )

    def timestamp(entry):
        return entry["recording_date"] or datetime.min

    ordered = sorted(entries.values(), key=timestamp)
    days = groupby(ordered, key=lambda r: timestamp(r).date())
    rows = []
    for number, (_, records) in enumerate(days, (last or 0) + 1):
        parts = list(records)
        for index, record in enumerate(parts, 1):
            suffix = f"-{index}" if len(parts) > 1 else ""
            rows.append(
                dict(
                    course_code=assignment.course_code,
                    rec_user_id=assignment.rec_user_id,
                    episode_number=number,
                    title=f"{prefix} - Episode {number}{suffix}",
                    source_url=record["source_url"],
                    recording_date=record["recording_date"],
                    persian_date_str=record.get("persian_date_str", ""),
                    status="pending",
                )
            )
    statement = insert(RecordedEpisode).on_conflict_do_nothing(index_elements=["source_url"])
    await session.execute(statement, rows)
    await session.commit()


async def scan():
    async with async_session() as session:
        rows = (
            await session.execute(
                select(RecUserCourse, Course, RecUser)
                .join(Course, Course.code == RecUserCourse.course_code)
                .join(RecUser, RecUser.id == RecUserCourse.rec_user_id)
                .where(Course.online_class_id.is_not(None))
            )
        ).all()
    for assignment, course, user in rows:
        try:
            records = await asyncio.to_thread(
                fetch_recording_list,
                course.domain,
                user.username,
                user.password,
                course.online_class_id,
            )
            async with async_session() as session:
                await queue_recordings(
                    session, assignment, assignment.title_prefix or course.name, records
                )
        except Exception:
            log.exception("Scan failed for course %s", course.code)
