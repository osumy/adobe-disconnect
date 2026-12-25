import os
import time
import json
import logging
import threading
from datetime import datetime
from sqlalchemy import select, update
from adobe_disconnect.recording.capture import record_episode

from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecUserCourse, RecordedEpisode, RecUser, Course
from adobe_disconnect.config import config
from adobe_disconnect.platforms.namasha import Namasha

log = logging.getLogger("recorder")

# ---------- Namasha client (replaces Aparat) ----------
_namasha_client = None

def get_namasha():
    global _namasha_client
    if _namasha_client is None:
        _namasha_client = Namasha(
            username=config.NAMASHA_USERNAME,
            password=config.NAMASHA_PASSWORD
        )
    return _namasha_client

from .settings import get_effective_config
from adobe_disconnect.upload import publish

# ----------------------------------------------------------------------
# Flag file paths
# ----------------------------------------------------------------------
PAUSE_FLAG   = "/tmp/recording_paused_flag"
SKIP_FLAG    = "/tmp/recording_skip_flag"
STOP_FF_FLAG = "/tmp/recording_stop_flag"

# ----------------------------------------------------------------------
# Public API for handlers (import these in handlers.py)
# ----------------------------------------------------------------------
async def request_stop():
    """Called by the Stop button. Sets pause + stop flags."""
    with open(STOP_FF_FLAG, "w") as f: f.write("1")
    with open(PAUSE_FLAG, "w") as f: f.write("1")
    await __handle_stopped_episode()

async def request_skip():
    """Called by the Skip button. Sets skip + stop flags."""
    with open(STOP_FF_FLAG, "w") as f: f.write("1")
    with open(SKIP_FLAG, "w") as f: f.write("1")
    await __handle_stopped_episode()

def request_resume():
    """Called by the Start button. Clears all flags."""
    for f in (PAUSE_FLAG, SKIP_FLAG, STOP_FF_FLAG):
        try: os.remove(f)
        except FileNotFoundError: pass

# ----------------------------------------------------------------------
# Internal helpers
# ----------------------------------------------------------------------
async def __handle_stopped_episode():
    """Reset all episodes currently stuck in 'recording' status to pending,
    schedule file cleanup for each, and set last_error."""
    async with async_session() as session:
        result = await session.execute(
            select(RecordedEpisode).where(RecordedEpisode.status == "recording")
        )
        episodes = result.scalars().all()
        for episode in episodes:
            await session.execute(
                update(RecordedEpisode)
                .where(RecordedEpisode.id == episode.id)
                .values(
                    status="pending",
                    file_path=None,
                    recorded_at=None,
                    last_error="Recording stopped/skipped by user"
                )
            )
            # Schedule file cleanup after a delay (allows ffmpeg to finish)
            def cleanup(ep_id=episode.id):
                time.sleep(45)
                path = os.path.join(config.FILES_PATH, f"{ep_id}.mp4")
                if os.path.exists(path):
                    try:
                        os.remove(path)
                    except OSError:
                        pass
            threading.Thread(target=cleanup, daemon=True).start()
        await session.commit()

def __is_paused():   return os.path.exists(PAUSE_FLAG)
def __is_skip():     return os.path.exists(SKIP_FLAG)

def __clear_stop():  
    try: 
        os.remove(STOP_FF_FLAG) 
    except FileNotFoundError: 
        pass
def __clear_skip():
    try:
         os.remove(SKIP_FLAG)
    except FileNotFoundError:
        pass

# ----------------------------------------------------------------------
# Recording + Upload (unchanged except flag checks rely on helpers above)
# ----------------------------------------------------------------------
async def record_and_upload(episode, session):
    course = await session.get(Course, episode.course_code)
    rec_user = await session.get(RecUser, episode.rec_user_id)    
    rec_user_course = await session.get(RecUserCourse, (episode.rec_user_id, episode.course_code))
    if not rec_user_course or not course:
        raise Exception("Missing course or assignment data")

    # Get effective recording settings
    cfg = get_effective_config(rec_user_course)
    output_file = os.path.join(config.FILES_PATH, f"{episode.id}.mp4")
    os.makedirs(config.FILES_PATH, exist_ok=True)

    await session.execute(
        update(RecordedEpisode)
        .where(RecordedEpisode.id == episode.id)
        .values(status="recording")
    )
    await session.commit()

    recording_success = False
    try:
        recording_success = record_episode(
            source_url=episode.source_url,
            output_file=output_file,
            domain=course.domain,
            username=rec_user.username,
            password=rec_user.password,
            resolution=cfg["resolution"],
            framerate=cfg["framerate"],
            crf=cfg["crf"],
            audio_bitrate=cfg["audio_bitrate"]
        )
    except RuntimeError as e:
        if "stopped by user" in str(e).lower():
            log.info(f"Episode {episode.id} recording stopped by user")
            return
        else:
            log.error(f"Runtime error during recording of episode {episode.id}: {e}")
            await session.execute(update(RecordedEpisode).where(RecordedEpisode.id == episode.id).values(status="failed", last_error=str(e)[:500]))
            await session.commit()
            return
    except Exception as e:
        log.error(f"Recording failed for episode {episode.id}: {e}")
        await session.execute(update(RecordedEpisode).where(RecordedEpisode.id == episode.id).values(status="failed", last_error=str(e)[:500]))
        await session.commit()
        return

    if not recording_success:
        # Stopped by user – status already handled by __handle_stopped_episode
        log.info(f"Episode {episode.id} recording was stopped – skipping upload")
        return

    # Success
    await session.execute(
        update(RecordedEpisode)
        .where(RecordedEpisode.id == episode.id)
        .values(status="recorded", file_path=output_file, recorded_at=datetime.utcnow())
    )
    await session.commit()

    await publish(session,episode,get_namasha(),attempts=3)

# ----------------------------------------------------------------------
# Main recorder cycle
# ----------------------------------------------------------------------
async def _recorder_cycle():
    if __is_paused():
        log.info("Recording is paused – cycle skipped")
        return

    async with async_session() as session:
        assignments = await session.execute(select(RecUserCourse))
        assignments = assignments.scalars().all()

        for ass in assignments:
            # Stop if paused (Stop button pressed during a previous episode)
            if __is_paused():
                log.info("Pause flag detected – ending cycle")
                break

            episode = await session.execute(
                select(RecordedEpisode)
                .where(
                    RecordedEpisode.course_code == ass.course_code,
                    RecordedEpisode.rec_user_id == ass.rec_user_id,
                    RecordedEpisode.status == "pending"
                )
                .order_by(RecordedEpisode.episode_number.asc())
                .limit(1)
            )
            episode = episode.scalar_one_or_none()
            if episode is None:
                continue

            log.info(f"Processing episode {episode.id}: {episode.title}")
            await record_and_upload(episode, session)

            # After finishing this episode (success / fail / stopped)
            if __is_skip():
                __clear_skip()
                log.info("Skip flag consumed – moving to next assignment")
                continue

            if __is_paused():
                log.info("Pause flag detected after episode – ending cycle")
                break

    __clear_stop()   # always remove the ffmpeg stop flag after a full cycle

def run_recorder_cycle():
    import asyncio
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(_recorder_cycle())
    except Exception as e:
        log.error(f"Recorder cycle crashed: {e}")
    finally:
        loop.close()

def recorder_worker():
    while True:
        run_recorder_cycle()
        time.sleep(30)

def start_recorder():
    t = threading.Thread(target=recorder_worker, daemon=True)
    t.start()
    log.info("Recorder thread started")
