from unittest.mock import AsyncMock, Mock

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from adobe_disconnect.bot import episodes, preferences
from adobe_disconnect.storage.models import RecordedEpisode


def context():
    return FSMContext(storage=MemoryStorage(), key=StorageKey(bot_id=1, chat_id=1, user_id=1))


async def test_episode_pages(sessions, monkeypatch):
    monkeypatch.setattr(episodes, "async_session", sessions)
    async with sessions() as session:
        session.add_all(
            [
                RecordedEpisode(
                    course_code="x",
                    rec_user_id=1,
                    source_url=str(i),
                    episode_number=i,
                    title="Course",
                )
                for i in range(11)
            ]
        )
        await session.commit()
    callback = AsyncMock()
    state = context()
    callback.data = "list_parts:1:x"
    await episodes.list_parts_callback(callback, state)
    assert len((await state.get_data())["episode_ids"]) == 10
    markup = callback.message.answer.call_args.kwargs["reply_markup"]
    callback.data = markup.inline_keyboard[-2][0].callback_data
    await episodes.list_parts_callback(callback, state)
    assert (await state.get_data())["episode_ids"] == [11]


async def test_bad_settings_allow_retry(monkeypatch):
    state = context()
    await state.set_state(preferences.DefaultConfig.waiting_for_json)
    message = AsyncMock()
    message.text = "[]"
    save = Mock()
    monkeypatch.setattr(preferences, "update_defaults", save)
    await preferences.save_settings(message, state)
    assert await state.get_state() is not None
    message.text = '{"framerate":10}'
    await preferences.save_settings(message, state)
    assert await state.get_state() is None
    save.assert_called_once_with({"framerate": 10})
