"""Database-backed publishing shared by the recorder and manual retry CLI."""

import asyncio
import logging
from pathlib import Path

from sqlalchemy import update

from adobe_disconnect.config import config
from adobe_disconnect.storage.models import Course, RecordedEpisode, RecUserCourse, utc_now

log = logging.getLogger(__name__)


async def playlist_for(session, client, assignment, course):
    if not assignment.playlist_id:
        name = assignment.title_prefix or course.name
        try:
            playlist_id = int(await asyncio.to_thread(client.create_playlist, name))
        except Exception as exc:
            log.warning(
                "Playlist unavailable (%s), uploading without a playlist", type(exc).__name__
            )
            return []
        assignment.playlist_id = playlist_id
        await session.commit()
    return [assignment.playlist_id]


async def publish(session, episode, client, *, attempts=1):
    """Claim the episode before remote I/O. Preserve successful recordings on failure."""
    path = Path(episode.file_path or Path(config.FILES_PATH) / f"{episode.id}.mp4")
    course = await session.get(Course, episode.course_code)
    assignment = await session.get(RecUserCourse, (episode.rec_user_id, episode.course_code))
    if not course or not assignment or not path.is_file() or not path.stat().st_size:
        log.warning("Missing course, assignment or video for episode %s", episode.id)
        return False
    result = await session.execute(
        update(RecordedEpisode)
        .where(RecordedEpisode.id == episode.id, RecordedEpisode.status.in_(["recorded", "failed"]))
        .values(status="uploading")
    )
    await session.commit()
    if not result.rowcount:
        return False
    ids = await playlist_for(session, client, assignment, course)
    for attempt in range(attempts):
        try:
            await asyncio.to_thread(
                client.upload_video,
                file_path=str(path),
                title=episode.title,
                description=episode.persian_date_str or "",
                tags=assignment.tags or "",
                category_id=9,
                playlist_ids=ids,
            )
        except Exception as exc:
            episode.retry_count_upload += 1
            episode.last_error = type(exc).__name__
            log.warning(
                "Upload attempt %s for %s failed (%s)", attempt + 1, episode.id, episode.last_error
            )
            if attempt + 1 < attempts:
                await asyncio.sleep(5)
                continue
            episode.status = "failed"
            await session.commit()
            return False
        episode.status = "uploaded"
        episode.last_error = None
        episode.uploaded_at = utc_now()
        await session.commit()
        return True
