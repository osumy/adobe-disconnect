import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select, update

from adobe_disconnect.bot.keyboards import recording_menu
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecordedEpisode

router = Router()
log = logging.getLogger(__name__)
STATUS_LABELS = {
    "pending": "Pending",
    "recording": "Recording",
    "recorded": "Recorded",
    "uploading": "Uploading",
    "uploaded": "Uploaded",
    "failed": "Failed",
}

EDITABLE = ("pending", "recorded", "uploaded", "failed")


class ChangeEpisodeStatus(StatesGroup):
    selecting_episode = State()
    selecting_new_status = State()


@router.callback_query(F.data.startswith("list_parts:"))
async def list_parts_callback(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    if len(parts) not in (3, 4):
        await callback.answer()
        return
    rec_user_id = int(parts[1])
    course_code = parts[2]
    page = int(parts[3]) if len(parts) == 4 else 0
    page_size = 10

    async with async_session() as session:
        result = await session.execute(
            select(RecordedEpisode)
            .where(
                RecordedEpisode.rec_user_id == rec_user_id,
                RecordedEpisode.course_code == course_code,
            )
            .order_by(RecordedEpisode.episode_number, RecordedEpisode.id)
            .offset(page * page_size)
            .limit(page_size + 1)
        )
        episodes = result.scalars().all()

    if not episodes:
        await callback.message.answer("No episodes have been found for this course yet.")
        await callback.answer()
        return

    keyboard_buttons = []
    for ep in episodes[:page_size]:
        label = STATUS_LABELS.get(ep.status, ep.status)
        keyboard_buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{ep.title} · {label}", callback_data=f"change_status:{ep.id}"
                )
            ]
        )
    navigation = []
    for index, name in ((page - 1, "Previous"), (page + 1, "Next")):
        if index >= 0 and (index < page or len(episodes) > page_size):
            navigation.append(
                InlineKeyboardButton(
                    text=name, callback_data=f"list_parts:{rec_user_id}:{course_code}:{index}"
                )
            )
    if navigation:
        keyboard_buttons.append(navigation)
    message_text = f"📑 Episodes · Page {page + 1}"
    # Cancel/back button
    keyboard_buttons.append(
        [InlineKeyboardButton(text="🔙 Back", callback_data="cancel_change_status")]
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)

    await state.set_state(ChangeEpisodeStatus.selecting_episode)
    await state.set_data({"episode_ids": [ep.id for ep in episodes[:page_size]]})
    await callback.message.answer(message_text, reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data == "cancel_change_status", ChangeEpisodeStatus.selecting_episode)
@router.callback_query(F.data == "cancel_change_status", ChangeEpisodeStatus.selecting_new_status)
async def cancel_change_status(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("Canceled.", reply_markup=recording_menu)
    await callback.answer()


@router.callback_query(F.data.startswith("change_status:"), ChangeEpisodeStatus.selecting_episode)
async def select_episode_for_status_change(callback: CallbackQuery, state: FSMContext):
    episode_id = int(callback.data.split(":")[1])
    if episode_id not in (await state.get_data()).get("episode_ids", []):
        await callback.answer("Please use a button on the current page.", show_alert=True)
        return
    async with async_session() as session:
        episode = await session.get(RecordedEpisode, episode_id)
        if not episode:
            await callback.answer("Episode not found.", show_alert=True)
            return

    await state.update_data(episode_id=episode_id)
    await state.set_state(ChangeEpisodeStatus.selecting_new_status)

    current_label = STATUS_LABELS.get(episode.status, episode.status)

    message_text = f"{episode.title}\nCurrent status: {current_label}\nChoose a new status."

    # Offer common statuses (excluding transient ones like recording/uploading)
    available = EDITABLE
    buttons = []
    for s in available:
        label = STATUS_LABELS.get(s, s)
        callback_data = f"set_status:{episode_id}:{s}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=callback_data)])
    buttons.append([InlineKeyboardButton(text="🔙 Back", callback_data="cancel_change_status")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

    await callback.message.answer(message_text, reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data.startswith("set_status:"), ChangeEpisodeStatus.selecting_new_status)
async def set_episode_status(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer("Invalid request.", show_alert=True)
        return
    episode_id = int(parts[1])
    new_status = parts[2]
    if new_status not in EDITABLE or (await state.get_data()).get("episode_id") != episode_id:
        await callback.answer("Invalid request.", show_alert=True)
        return

    async with async_session() as session:
        episode = await session.get(RecordedEpisode, episode_id)
        if not episode:
            await callback.answer("Episode not found.", show_alert=True)
            return
        result = await session.execute(
            update(RecordedEpisode)
            .where(RecordedEpisode.id == episode_id, RecordedEpisode.status.in_(EDITABLE))
            .values(status=new_status)
        )
        if not result.rowcount:
            await callback.answer("This episode is being recorded or uploaded.", show_alert=True)
            return
        await session.commit()

    await state.clear()
    status_label = STATUS_LABELS[new_status]
    await callback.message.answer(
        f"✅ Status changed to {status_label}.", reply_markup=recording_menu
    )
    await callback.answer()
