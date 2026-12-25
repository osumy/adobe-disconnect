from unittest.mock import AsyncMock

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from sqlalchemy import select, text

from adobe_disconnect.bot import accounts
from adobe_disconnect.storage.credentials import prepare_key
from adobe_disconnect.storage.models import RecUser


async def test_account_creation_encrypts_pending_and_stored_credentials(
    key_file, sessions, monkeypatch
):
    prepare_key(encrypted_accounts=False)
    state = FSMContext(storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=22, user_id=22))
    await state.update_data(username="operator")
    message = AsyncMock()
    message.text = "example-private-value"
    await accounts.process_password(message, state)
    message.delete.assert_awaited_once()
    pending = await state.get_data()
    assert "password" not in pending
    assert message.text.encode() not in pending["password_token"]

    def fetch(domain, username, password):
        assert (username, password) == ("operator", message.text)
        return "Example"

    monkeypatch.setattr(accounts, "fetch_full_name", fetch)
    monkeypatch.setattr(accounts, "async_session", sessions)
    callback = AsyncMock()
    callback.data = "major:0"
    await accounts.process_major(callback, state)
    assert await state.get_data() == {}
    async with sessions() as session:
        assert (await session.scalar(select(RecUser))).password == message.text
        token = await session.scalar(text("SELECT password FROM rec_users"))
        assert isinstance(token, bytes) and message.text.encode() not in token
