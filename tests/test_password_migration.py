import pytest
from cryptography.fernet import Fernet
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from adobe_disconnect.config import config
from adobe_disconnect.storage.credentials import CredentialError, decrypt_password
from adobe_disconnect.storage.database import init_db
from adobe_disconnect.storage.models import RecUser


@pytest.fixture
async def database(tmp_path, key_file):
    engine = create_async_engine(
        "sqlite+aiosqlite:///" + (tmp_path / "legacy.db").as_posix(), hide_parameters=True
    )
    try:
        yield engine
    finally:
        await engine.dispose()


async def raw_passwords(db):
    async with db.connect() as conn:
        return (
            (await conn.exec_driver_sql("SELECT password FROM rec_users ORDER BY id"))
            .scalars()
            .all()
        )


@pytest.mark.parametrize("journal", ["DELETE", "WAL"])
async def test_migrate_existing_database_once(database, key_file, journal):
    value = "legacy:gAAAA-fake-prefix-🌏"
    async with database.begin() as conn:
        await conn.exec_driver_sql(f"PRAGMA journal_mode={journal}")
        await conn.exec_driver_sql("""CREATE TABLE rec_users (
            id INTEGER PRIMARY KEY, username VARCHAR UNIQUE NOT NULL,
            password VARCHAR NOT NULL, full_name VARCHAR, major_id INTEGER
        )""")
        await conn.exec_driver_sql(
            "INSERT INTO rec_users VALUES (7,'test',?,'Example',2)", (value,)
        )
        await conn.exec_driver_sql(
            "CREATE TABLE old_data (id INTEGER PRIMARY KEY, rec_user_id INTEGER)"
        )
        await conn.exec_driver_sql("INSERT INTO old_data VALUES (11,7)")
    await init_db(database)
    (token,) = await raw_passwords(database)
    assert isinstance(token, bytes)
    assert value.encode() not in token
    assert Fernet(key_file.read_bytes()).decrypt(token).decode() == value
    await init_db(database)
    assert await raw_passwords(database) == [token]
    async with async_sessionmaker(database)() as session:
        account = await session.get(RecUser, 7)
        assert (account.username, account.password, account.full_name, account.major_id) == (
            "test",
            value,
            "Example",
            2,
        )
    async with database.connect() as conn:
        assert (await conn.exec_driver_sql("SELECT * FROM old_data")).one() == (11, 7)
    for path in key_file.parent.parent.glob("legacy.db*"):
        assert value.encode() not in path.read_bytes()


async def test_new_and_updated_passwords_use_encrypted_blobs(database):
    await init_db(database)
    sessions = async_sessionmaker(database)
    async with sessions.begin() as session:
        session.add(RecUser(id=1, username="demo", password="initial"))
    (token,) = await raw_passwords(database)
    assert decrypt_password(token) == "initial"
    async with sessions.begin() as session:
        await session.execute(update(RecUser).where(RecUser.id == 1).values(password="replacement"))
    (updated,) = await raw_passwords(database)
    assert updated != token
    assert decrypt_password(updated) == "replacement"
    async with sessions() as session:
        assert (await session.get(RecUser, 1)).password == "replacement"


async def test_wrong_key_and_corruption_do_not_rewrite_mixed_rows(database, key_file, monkeypatch):
    await init_db(database)
    async with database.begin() as conn:
        await conn.exec_driver_sql(
            "INSERT INTO rec_users(id,username,password) VALUES (1,'legacy','old')"
        )
        await conn.execute(
            RecUser.__table__.insert().values(id=2, username="second", password="new")
        )
    before = await raw_passwords(database)
    with monkeypatch.context() as environment:
        environment.setattr(config, "LMS_ENCRYPTION_KEY", Fernet.generate_key().decode())
        with pytest.raises(CredentialError, match="Cannot decrypt"):
            await init_db(database)
    assert await raw_passwords(database) == before
    await init_db(database)
    migrated = await raw_passwords(database)
    assert decrypt_password(migrated[0]) == "old"
    assert migrated[1] == before[1]
    async with database.begin() as conn:
        await conn.exec_driver_sql("UPDATE rec_users SET password=? WHERE id=2", (b"damaged",))
    with pytest.raises(CredentialError, match="Cannot decrypt"):
        await init_db(database)
    assert await raw_passwords(database) == [migrated[0], b"damaged"]


async def test_lost_key_does_not_create_new_key(database, key_file):
    await init_db(database)
    async with async_sessionmaker(database).begin() as session:
        session.add(RecUser(username="demo", password="sample"))
    before = await raw_passwords(database)
    key_file.unlink()
    with pytest.raises(CredentialError, match="Missing"):
        await init_db(database)
    assert not key_file.exists()
    assert await raw_passwords(database) == before


async def test_mid_migration_write_error_rolls_back_all_rows(database):
    await init_db(database)
    async with database.begin() as conn:
        await conn.exec_driver_sql(
            "INSERT INTO rec_users (id,username,password) VALUES (?,?,?)",
            [(1, "one", "first"), (2, "two", "second")],
        )
        await conn.exec_driver_sql("""
            CREATE TRIGGER reject_second BEFORE UPDATE OF password ON rec_users
            WHEN OLD.id = 2
            BEGIN SELECT RAISE(ABORT, 'simulated failure'); END
        """)
    with pytest.raises(IntegrityError):
        await init_db(database)
    assert await raw_passwords(database) == ["first", "second"]
    async with database.begin() as conn:
        await conn.exec_driver_sql("DROP TRIGGER reject_second")
    await init_db(database)
    assert [decrypt_password(value) for value in await raw_passwords(database)] == [
        "first",
        "second",
    ]
