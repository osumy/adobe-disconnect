import asyncio
import os
from getpass import getpass

from sqlalchemy import select

from adobe_disconnect.platforms.namasha import Namasha
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import Course, RecordedEpisode
from adobe_disconnect.upload import publish


async def main():
    # 1. Connect to Namasha
    client = Namasha()
    try:
        client.login()
        print("Namasha session loaded.\n")
    except Exception:
        username = os.getenv("NAMASHA_USERNAME") or input("Namasha username: ").strip()
        password = os.getenv("NAMASHA_PASSWORD") or getpass("Namasha password: ").strip()
        client = Namasha(username, password)
        client.login()
        print("Login successful.\n")

    # 2. List courses that have retryable episodes
    async with async_session() as session:
        # Get distinct course codes with at least one failed episode
        result = await session.execute(
            select(RecordedEpisode.course_code, Course.name)
            .join(Course, RecordedEpisode.course_code == Course.code)
            .where(RecordedEpisode.status.in_(["failed", "recorded"]))
            .distinct()
        )
        courses = result.all()
        if not courses:
            print("No retryable episodes found.")
            return

        print("Courses with retryable uploads:")
        for idx, (code, name) in enumerate(courses, 1):
            print(f"{idx}. {name} ({code})")

        choice = input("\nSelect a course number (or 'q' to quit): ").strip()
        if choice.lower() == "q":
            return
        try:
            course_idx = int(choice) - 1
            if course_idx < 0:
                raise ValueError
            selected_code = courses[course_idx][0]
            selected_name = courses[course_idx][1]
        except (ValueError, IndexError):
            print("Invalid selection.")
            return

        # 3. Fetch retryable episodes for this course
        result = await session.execute(
            select(RecordedEpisode)
            .where(
                RecordedEpisode.course_code == selected_code,
                RecordedEpisode.status.in_(["failed", "recorded"]),
            )
            .order_by(RecordedEpisode.episode_number.asc())
        )
        episodes = result.scalars().all()

        print(f"\nFailed episodes for {selected_name}:")
        for i, ep in enumerate(episodes, 1):
            print(f"  {i}. {ep.title} (ID {ep.id})")

        if not episodes:
            print("No retryable episodes for this course.")
            return

        sel = input("\nEnter episode number(s) to retry (comma‑separated, or 'all'): ").strip()
        if sel.lower() == "all":
            selected = episodes
        else:
            try:
                indices = [int(x.strip()) - 1 for x in sel.split(",")]
                if min(indices) < 0:
                    raise ValueError
                selected = [episodes[i] for i in dict.fromkeys(indices)]
            except (ValueError, IndexError):
                print("Invalid input.")
                return

        # 4. Upload them one by one
        print("\nStarting retry...")
        success = 0
        for ep in selected:
            ok = await publish(session, ep, client)
            if ok:
                success += 1

        print(f"\nDone. {success}/{len(selected)} episodes re‑uploaded successfully.")


if __name__ == "__main__":
    asyncio.run(main())
