import asyncio
import os
import sys
from datetime import datetime

from sqlalchemy import select, update
from adobe_disconnect.storage.database import async_session, engine
from adobe_disconnect.storage.models import RecUserCourse, RecordedEpisode, Course, RecUser
from adobe_disconnect.config import config
from adobe_disconnect.platforms.namasha import Namasha

# ----------------------------------------------------------------------
# Helper functions (adapted from recorder.py)
# ----------------------------------------------------------------------
async def get_or_create_playlist(client, rec_user_course, course):
    """Return the playlist ID to use. If none stored, create a new one."""
    if rec_user_course.playlist_id:
        return rec_user_course.playlist_id

    playlist_name = rec_user_course.title_prefix or course.name
    try:
        new_id = client.create_playlist(playlist_name)
        pid = int(new_id)
        # update the database immediately
        async with async_session() as session:
            rcu = await session.get(RecUserCourse, (rec_user_course.rec_user_id, rec_user_course.course_code))
            if rcu:
                rcu.playlist_id = pid
                await session.commit()
        print(f"  Created playlist '{playlist_name}' (ID {pid})")
        return pid
    except Exception as e:
        print(f"  Failed to create playlist: {e}")
        return None


async def upload_episode(episode, client):
    """Upload a single episode to Namasha and update its status."""
    async with async_session() as session:
        # Fetch course and assignment data
        course = await session.get(Course, episode.course_code)
        rec_user_course = await session.get(RecUserCourse, (episode.rec_user_id, episode.course_code))
        if not course or not rec_user_course:
            print(f"  Missing course/assignment data for episode {episode.id}")
            return False

        # Prepare title and description
        title = episode.title
        description = episode.persian_date_str or ""
        tags = rec_user_course.tags or "ویدیوی ضبط شده,شهید بهشتی,دانشکده ریاضی"

        # Playlist ID
        playlist_id = await get_or_create_playlist(client, rec_user_course, course)
        pl_ids = [playlist_id] if playlist_id else []

        video_path = os.path.join(config.FILES_PATH, f"{episode.id}.mp4")
        if not os.path.exists(video_path):
            print(f"  File not found: {video_path} – skipping")
            return False

        print(f"  Uploading '{title}' ...")
        try:
            video_id, video_url = client.upload_video(
                file_path=video_path,
                title=title,
                description=description,
                tags=tags,
                category_id=9,          # Education
                playlist_ids=pl_ids
            )
            # Update episode status to uploaded
            await session.execute(
                update(RecordedEpisode)
                .where(RecordedEpisode.id == episode.id)
                .values(status="uploaded", uploaded_at=datetime.utcnow(), last_error=None)
            )
            await session.commit()
            print(f"    Success: id={video_id}, url={video_url}")
            return True
        except Exception as e:
            error_msg = str(e)[:500]
            print(f"    Failed: {error_msg}")
            await session.execute(
                update(RecordedEpisode)
                .where(RecordedEpisode.id == episode.id)
                .values(last_error=error_msg)
            )
            await session.commit()
            return False


# ----------------------------------------------------------------------
# Main interactive routine
# ----------------------------------------------------------------------
async def main():
    # 1. Connect to Namasha
    client = Namasha()
    try:
        client.login()
        print("Namasha session loaded.\n")
    except Exception:
        username = os.getenv("NAMASHA_USERNAME") or input("Namasha username: ").strip()
        password = os.getenv("NAMASHA_PASSWORD") or input("Namasha password: ").strip()
        client = Namasha(username, password)
        client.login()
        print("Login successful.\n")

    # 2. List courses that have failed episodes
    async with async_session() as session:
        # Get distinct course codes with at least one failed episode
        result = await session.execute(
            select(RecordedEpisode.course_code, Course.name)
            .join(Course, RecordedEpisode.course_code == Course.code)
            .where(RecordedEpisode.status == "failed")
            .distinct()
        )
        courses = result.all()
        if not courses:
            print("No failed episodes found.")
            return

        print("Courses with failed uploads:")
        for idx, (code, name) in enumerate(courses, 1):
            print(f"{idx}. {name} ({code})")

        choice = input("\nSelect a course number (or 'q' to quit): ").strip()
        if choice.lower() == 'q':
            return
        try:
            course_idx = int(choice) - 1
            selected_code = courses[course_idx][0]
            selected_name = courses[course_idx][1]
        except (ValueError, IndexError):
            print("Invalid selection.")
            return

        # 3. Fetch failed episodes for this course
        result = await session.execute(
            select(RecordedEpisode)
            .where(
                RecordedEpisode.course_code == selected_code,
                RecordedEpisode.status == "failed"
            )
            .order_by(RecordedEpisode.episode_number.asc())
        )
        episodes = result.scalars().all()

        print(f"\nFailed episodes for {selected_name}:")
        for i, ep in enumerate(episodes, 1):
            print(f"  {i}. {ep.title} (ID {ep.id})")

        if not episodes:
            print("No failed episodes for this course.")
            return

        sel = input("\nEnter episode number(s) to retry (comma‑separated, or 'all'): ").strip()
        if sel.lower() == 'all':
            selected = episodes
        else:
            try:
                indices = [int(x.strip()) - 1 for x in sel.split(',')]
                selected = [episodes[i] for i in indices]
            except (ValueError, IndexError):
                print("Invalid input.")
                return

        # 4. Upload them one by one
        print("\nStarting retry...")
        success = 0
        for ep in selected:
            ok = await upload_episode(ep, client)
            if ok:
                success += 1

        print(f"\nDone. {success}/{len(selected)} episodes re‑uploaded successfully.")


if __name__ == "__main__":
    asyncio.run(main())
