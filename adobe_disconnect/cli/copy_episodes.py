import asyncio
import os
import shutil
from collections import defaultdict

import jdatetime
from sqlalchemy import select

from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecUserCourse, RecordedEpisode, RecUser, Course


async def main():
    print("=== Copy episodes by course ===")

    # 1. List assignments
    async with async_session() as session:
        result = await session.execute(
            select(RecUserCourse, RecUser.full_name, Course.name)
            .join(RecUser, RecUserCourse.rec_user_id == RecUser.id)
            .join(Course, RecUserCourse.course_code == Course.code)
        )
        rows = result.all()
        if not rows:
            print("No courses found.")
            return

        print("Available assignments:")
        for i, (rc, user_name, course_name) in enumerate(rows, 1):
            print(f"{i}. {course_name} (user: {user_name})")

        choice = input("\nSelect assignment number: ").strip()
        try:
            idx = int(choice) - 1
            rec_user_course, user_name, course_name = rows[idx]
        except (ValueError, IndexError):
            print("Invalid selection.")
            return

    # 2. Destination folder
    dest_folder = input("Enter destination folder path: ").strip()
    if not os.path.exists(dest_folder):
        try:
            os.makedirs(dest_folder, exist_ok=True)
            print(f"Created folder: {dest_folder}")
        except OSError as e:
            print(f"Cannot create folder: {e}")
            return

    # 3. Fetch episodes, ordered by date
    async with async_session() as session:
        episodes = await session.execute(
            select(RecordedEpisode)
            .where(
                RecordedEpisode.course_code == rec_user_course.course_code,
                RecordedEpisode.rec_user_id == rec_user_course.rec_user_id
            )
            .order_by(RecordedEpisode.recording_date.asc(), RecordedEpisode.episode_number.asc())
        )
        episodes = episodes.scalars().all()

    if not episodes:
        print("No episodes found.")
        return

    # 4. Group by Persian (Jalali) date, skip episodes without a date
    date_groups = defaultdict(list)
    skipped_no_date = 0
    for ep in episodes:
        if ep.recording_date is None:
            skipped_no_date += 1
            continue

        # Convert Gregorian datetime to Jalali date
        try:
            jdt = jdatetime.datetime.fromgregorian(datetime=ep.recording_date)
            jdate = jdt.date()   # Jalali date (year, month, day)
        except Exception as e:
            print(f"Conversion error for episode {ep.id}: {e} – skipping")
            continue

        date_groups[jdate].append(ep)

    if skipped_no_date:
        print(f"Skipped {skipped_no_date} episodes with missing recording date.")

    # 5. Copy with proper names
    copied = 0
    for jdate, group in date_groups.items():
        group.sort(key=lambda ep: ep.recording_date)
        total = len(group)
        # Build Persian date string, e.g., "1405-01-23"
        date_str = jdate.isoformat()

        for idx, ep in enumerate(group, start=1):
            if total > 1:
                new_name = f"{date_str}-part{idx}.mp4"
            else:
                new_name = f"{date_str}.mp4"

            if not ep.file_path or not os.path.exists(ep.file_path):
                print(f"SKIP episode {ep.id}: source file missing ({ep.file_path})")
                continue

            dest_path = os.path.join(dest_folder, new_name)
            try:
                shutil.copy2(ep.file_path, dest_path)
                print(f"Copied: {ep.file_path} -> {dest_path}")
                copied += 1
            except OSError as e:
                print(f"ERROR copying episode {ep.id}: {e}")

    total_valid = sum(len(g) for g in date_groups.values())
    print(f"\nDone. {copied}/{total_valid} episodes copied.")

if __name__ == "__main__":
    asyncio.run(main())
