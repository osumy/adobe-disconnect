from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from adobe_disconnect.storage.models import Base

DATABASE_URL = "sqlite+aiosqlite:///adobe.db"

engine = create_async_engine(DATABASE_URL, echo=False, hide_parameters=True)
async_session = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
