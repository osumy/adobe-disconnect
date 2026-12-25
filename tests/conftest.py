import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from adobe_disconnect.storage.models import Base


@pytest.fixture
async def sessions():
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()


@pytest.fixture
def key_file(tmp_path, monkeypatch):
    from adobe_disconnect.config import config
    from adobe_disconnect.storage.credentials import cipher

    path = tmp_path / "keys" / "lms.key"
    monkeypatch.setattr(config, "LMS_ENCRYPTION_KEY", None)
    monkeypatch.setattr(config, "LMS_KEY_FILE", path)
    cipher.cache_clear()
    yield path
    cipher.cache_clear()
