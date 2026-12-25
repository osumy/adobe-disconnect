from sqlalchemy import update

from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecordedEpisode, RecUserCourse, utc_now

from .common import choose_assignment


async def upload_course(client, downloads):
    selection = await choose_assignment()
    if not selection:
        return
    assignment, name, episodes = selection
    by_id = {ep.id: ep for ep in episodes}
    for episode in episodes:
        print(f"{episode.id}: {episode.title} [{episode.status}]")
    choice = input("Playlist: (e)xisting ID, (c)reate or (s)kip? ").lower()
    playlist = []
    if choice == "e":
        playlist = [int(input("Playlist ID: "))]
    elif choice == "c":
        pid = int(client.create_playlist(assignment.title_prefix or name))
        async with async_session() as session:
            stored = await session.get(
                RecUserCourse, (assignment.rec_user_id, assignment.course_code)
            )
            stored.playlist_id = pid
            await session.commit()
        playlist = [pid]

    for path, ep, _ in downloads(lambda item: by_id[int(item)]):
        async with async_session() as session:
            result = await session.execute(
                update(RecordedEpisode)
                .where(
                    RecordedEpisode.id == ep.id,
                    RecordedEpisode.status.in_(["recorded", "pending", "failed"]),
                )
                .values(status="uploading")
            )
            await session.commit()
            if not result.rowcount:
                print("Skipping active or already published episode", ep.id)
                continue
            try:
                _, url = client.upload_video(
                    path,
                    ep.title,
                    ep.persian_date_str or "",
                    assignment.tags or "",
                    playlist_ids=playlist,
                )
                values = dict(status="uploaded", uploaded_at=utc_now(), last_error=None)
                print(ep.title, url)
            except Exception as exc:
                values = dict(status="failed", last_error=type(exc).__name__)
                print(ep.title, values["last_error"])
            await session.execute(
                update(RecordedEpisode).where(RecordedEpisode.id == ep.id).values(**values)
            )
            await session.commit()
