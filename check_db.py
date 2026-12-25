import aiosqlite
import asyncio

async def show():
    async with aiosqlite.connect("adobe.db") as db:
        print("=== Courses ===")
        async with db.execute("SELECT * FROM courses") as cursor:
            async for row in cursor:
                print(row)

        print("\n=== RecUsers ===")
        async with db.execute("SELECT id, full_name, major_id FROM rec_users") as cursor:
            async for row in cursor:
                print(row)

        print("\n=== RecUserCourse ===")
        async with db.execute("SELECT * FROM rec_user_courses") as cursor:
            async for row in cursor:
                print(row)

        print("\n=== RecordedEpisode ===")
        async with db.execute("SELECT * FROM recorded_episodes") as cursor:
            async for row in cursor:
                print(row)


if __name__ == "__main__":
    asyncio.run(show())
