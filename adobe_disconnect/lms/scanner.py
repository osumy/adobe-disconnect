import time
import logging
import threading
from datetime import datetime, date
from itertools import groupby
import re

from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecUser, Course, RecUserCourse, RecordedEpisode
from adobe_disconnect.lms.client import fetch_recording_list

log = logging.getLogger("scanner")

def _extract_main_number(title: str) -> int:
    """
    Extract the main episode number from a title like 'درس - قسمت 7' or 'درس - قسمت 3-1'.
    Returns the integer before the dash (or the whole number if single).
    Example: '... قسمت 7' -> 7, '... قسمت 3-1' -> 3.
    """
    # pattern: space + "قسمت" + space + number(s)
    match = re.search(r'قسمت\s+(\d+)', title)
    if match:
        return int(match.group(1))
    return 0

async def _get_next_main_number(session, course_code: str, rec_user_id: int) -> int:
    """Get the next main episode number for this course/user (max existing + 1)."""
    from sqlalchemy import select
    result = await session.execute(
        select(RecordedEpisode.title).where(
            RecordedEpisode.course_code == course_code,
            RecordedEpisode.rec_user_id == rec_user_id
        )
    )
    max_main = 0
    for (title,) in result:
        max_main = max(max_main, _extract_main_number(title))
    return max_main + 1

def run_scan():
    """Perform one full scan cycle (synchronous)."""
    import asyncio
    from sqlalchemy import select, func

    log.info("Starting scanner cycle")
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    async def _scan():
        async with async_session() as session:
            # Fetch all assignments
            result = await session.execute(select(RecUserCourse))
            assignments = result.scalars().all()

            for ass in assignments:
                course = await session.get(Course, ass.course_code)
                rec_user = await session.get(RecUser, ass.rec_user_id)
                title_prefix = ass.title_prefix if ass.title_prefix else course.name

                if not course or not rec_user:
                    continue
                if course.online_class_id is None:
                    log.warning(f"online class ID missing for course {course.code}")
                    continue

                try:
                    recordings = fetch_recording_list(
                        course.domain,
                        rec_user.username,
                        rec_user.password,
                        course.online_class_id
                    )
                except Exception as e:
                    log.error(f"Failed to fetch recordings for {course.code}: {e}")
                    continue

                # Filter out duplicates by source_url
                new_recordings = []
                for rec in recordings:
                    exists = await session.execute(
                        select(RecordedEpisode).where(
                            RecordedEpisode.source_url == rec["source_url"]
                        )
                    )
                    if exists.scalar_one_or_none() is None:
                        new_recordings.append(rec)

                if not new_recordings:
                    continue

                # Sort by recording date (use a safe fallback)
                new_recordings.sort(
                    key=lambda r: r["recording_date"] if r["recording_date"] else datetime.min
                )

                # Determine starting ID for DB (just a unique counter)
                max_db_id = await session.execute(
                    select(func.max(RecordedEpisode.id))
                )
                next_db_id = (max_db_id.scalar() or 0) + 1

                # Determine starting MAIN number for titles
                next_main_num = await _get_next_main_number(session, course.code, rec_user.id)

                # Group by date
                def safe_date(rec):
                    return rec["recording_date"].date() if rec["recording_date"] else date(1900, 1, 1)

                # Sort again just to be safe (groupby needs sorted data)
                new_recordings.sort(key=safe_date)

                for d, group in groupby(new_recordings, key=safe_date):
                    group_list = list(group)
                    total_in_day = len(group_list)

                    for idx, rec in enumerate(group_list, start=1):
                        if total_in_day > 1:
                            episode_title = f"{title_prefix} - قسمت {next_main_num}-{idx}"
                        else:
                            episode_title = f"{title_prefix} - قسمت {next_main_num}"

                        new_ep = RecordedEpisode(
                            id=next_db_id,                     # manual ID to avoid auto-inc gaps
                            course_code=course.code,
                            rec_user_id=rec_user.id,
                            episode_number=next_main_num,       # meaningful display number
                            title=episode_title,
                            recording_date=rec["recording_date"] or datetime.utcnow(),
                            source_url=rec["source_url"],
                            persian_date_str=rec.get("persian_date_str", ""),
                            status="pending",
                            discovered_at=datetime.utcnow(),
                        )
                        session.add(new_ep)
                        log.info(
                            f"New episode: {course.code} ep #{next_main_num}"
                            f"{'-' + str(idx) if total_in_day > 1 else ''} – {episode_title}"
                        )
                        next_db_id += 1

                    # After the day, move to the next main number (only one increment per day)
                    next_main_num += 1

                await session.commit()

        log.info("Scanner cycle finished")

    loop.run_until_complete(_scan())
    loop.close()

def scanner_worker():
    """Main scanner loop – runs every 12 hours."""
    while True:
        try:
            run_scan()
        except Exception as e:
            log.error(f"Scanner crashed: {e}")
        time.sleep(2 * 3600)

def start_scanner():
    """Start a background thread for the scanner."""
    t = threading.Thread(target=scanner_worker, daemon=True)
    t.start()
    log.info("Scanner thread started")
