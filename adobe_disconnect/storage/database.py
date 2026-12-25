import logging

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from adobe_disconnect.storage.models import Base

from .credentials import CredentialError, decrypt_password, encrypt_password, prepare_key

DATABASE_URL = "sqlite+aiosqlite:///adobe.db"

engine = create_async_engine(DATABASE_URL, echo=False, hide_parameters=True)
async_session = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


log = logging.getLogger(__name__)


async def _migrate_passwords(conn: AsyncConnection) -> int:
    # Bypass ORM conversion. Legacy SQLite VARCHAR values are TEXT, new tokens
    # are BLOBs even when the column still has the original VARCHAR declaration.
    rows = (await conn.exec_driver_sql("SELECT id, password FROM rec_users")).all()
    prepare_key(encrypted_accounts=any(isinstance(value, bytes) for _, value in rows))
    updates = []
    for user_id, value in rows:
        if isinstance(value, bytes):
            # Validate every existing token before writing any changes.
            decrypt_password(value)
        elif isinstance(value, str):
            updates.append((encrypt_password(value), user_id))
        else:
            raise CredentialError("Unexpected password storage format in rec_users.")
    if updates:
        await conn.exec_driver_sql("UPDATE rec_users SET password=? WHERE id=?", updates)
    return len(updates)


async def init_db(db: AsyncEngine = engine) -> None:
    async with db.begin() as conn:
        await conn.exec_driver_sql("PRAGMA secure_delete=ON")
        await conn.exec_driver_sql("BEGIN IMMEDIATE")
        await conn.run_sync(Base.metadata.create_all)
        migrated = await _migrate_passwords(conn)

    if migrated:
        log.info("Encrypted LMS credentials for %d existing accounts", migrated)
        async with db.connect() as conn:
            # Remove historical pages from the WAL if this installation uses WAL mode.
            busy, _, _ = (await conn.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")).one()
            if busy:
                log.warning("SQLite WAL is busy. Close other readers and checkpoint the database.")
