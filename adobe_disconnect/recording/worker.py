import asyncio
import logging
from pathlib import Path
from threading import Event

from sqlalchemy import select, update

from adobe_disconnect.config import config
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import Course, RecordedEpisode, RecUser, RecUserCourse, utc_now
from adobe_disconnect.upload import publish

from .capture import record_episode
from .control import control
from .settings import get_effective_config

log = logging.getLogger(__name__)


async def record(session, episode, course, user, assignment) -> bool:
    folder = Path(config.FILES_PATH)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{episode.id}.mp4"
    partial = folder / f"{episode.id}.partial.mp4"
    claim = await session.execute(
        update(RecordedEpisode)
        .where(RecordedEpisode.id == episode.id, RecordedEpisode.status == "pending")
        .values(status="recording")
    )
    await session.commit()
    if not claim.rowcount:
        return False
    stop = Event()
    control.current = stop
    try:
        if not control.paused:
            completed = await asyncio.to_thread(
                record_episode,
                source_url=episode.source_url,
                output_file=str(partial),
                domain=course.domain,
                username=user.username,
                password=user.password,
                stop=stop,
                **get_effective_config(assignment),
            )
            if completed and not stop.is_set():
                partial.replace(target)
                episode.file_path = str(target)
                episode.recorded_at = utc_now()
                episode.status = "recorded"
                episode.last_error = None
                return True
        episode.status = "pending"
        episode.last_error = "Stopped by operator"
    except Exception as exc:
        episode.status = "pending" if stop.is_set() else "failed"
        episode.last_error = type(exc).__name__
        if not stop.is_set():
            episode.retry_count_record += 1
            log.error("Recording %s failed (%s)", episode.id, type(exc).__name__)
    finally:
        control.current = None
        await session.commit()
        partial.unlink(missing_ok=True)
    return False


async def run_cycle(client):
    """Process at most one pending episode per assignment in this pass."""
    if control.paused:
        return
    async with async_session() as session:
        assignments = (
            await session.execute(select(RecUserCourse.rec_user_id, RecUserCourse.course_code))
        ).all()
    for uid, code in assignments:
        if control.paused:
            return
        async with async_session() as session:
            episode = await session.scalar(
                select(RecordedEpisode)
                .where(
                    RecordedEpisode.rec_user_id == uid,
                    RecordedEpisode.course_code == code,
                    RecordedEpisode.status == "pending",
                )
                .order_by(RecordedEpisode.episode_number, RecordedEpisode.id)
                .limit(1)
            )
            if not episode:
                continue
            course = await session.get(Course, code)
            user = await session.get(RecUser, uid)
            assignment = await session.get(RecUserCourse, (uid, code))
            if not (course and user and assignment):
                continue
            if await record(session, episode, course, user, assignment) and client is not None:
                await publish(session, episode, client, attempts=3)
