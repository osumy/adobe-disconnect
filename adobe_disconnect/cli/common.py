from contextlib import contextmanager
from getpass import getpass

from sqlalchemy import select

from adobe_disconnect.config import config
from adobe_disconnect.platforms.namasha import Namasha
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import Course, RecordedEpisode, RecUser, RecUserCourse


@contextmanager
def namasha_client():
    name = config.NAMASHA_USERNAME or input("Namasha username: ").strip()
    client = Namasha(name, config.NAMASHA_PASSWORD)
    try:
        try:
            client.login()
        except ValueError:
            client.password = getpass("Namasha password: ")
            client.login()
        yield client
    finally:
        client.close()


async def choose_assignment():
    async with async_session() as session:
        rows = (
            await session.execute(
                select(RecUserCourse, RecUser.full_name, Course.name)
                .join(RecUser, RecUserCourse.rec_user_id == RecUser.id)
                .join(Course, RecUserCourse.course_code == Course.code)
            )
        ).all()
        if not rows:
            print("No assignments found.")
            return
        for index, (_, user, name) in enumerate(rows, 1):
            print(f"{index}. {name} ({user})")
        choice = input("Select assignment: ").strip()
        if not choice.isdecimal() or not 1 <= int(choice) <= len(rows):
            print("Invalid selection.")
            return
        assignment, _, name = rows[int(choice) - 1]
        episodes = (
            await session.scalars(
                select(RecordedEpisode)
                .where(
                    RecordedEpisode.course_code == assignment.course_code,
                    RecordedEpisode.rec_user_id == assignment.rec_user_id,
                )
                .order_by(
                    RecordedEpisode.recording_date,
                    RecordedEpisode.episode_number,
                    RecordedEpisode.id,
                )
            )
        ).all()
        if episodes:
            return assignment, name, episodes
        print("No episodes found.")
