"""Inspect queue status without printing credentials or recording URLs."""

import asyncio

from sqlalchemy import func, select

from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import Course, RecordedEpisode, RecUser, RecUserCourse


async def show():
    async with async_session() as session:
        for model in (RecUser, Course, RecUserCourse):
            total = await session.scalar(select(func.count()).select_from(model))
            print(f"{model.__tablename__}: {total}")
        for code, status, total in await session.execute(
            select(RecordedEpisode.course_code, RecordedEpisode.status, func.count()).group_by(
                RecordedEpisode.course_code, RecordedEpisode.status
            )
        ):
            print(f"{code}: {status} ({total})")


if __name__ == "__main__":
    asyncio.run(show())
