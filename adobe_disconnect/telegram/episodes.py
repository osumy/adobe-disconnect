import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select, update

from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecordedEpisode
from adobe_disconnect.telegram.keyboards import recording_menu

router = Router()
log = logging.getLogger(__name__)
STATUS_LABELS = {
    "pending": "در انتظار",
    "recording": "در حال ضبط",
    "recorded": "ضبط شده",
    "uploading": "در حال آپلود",
    "uploaded": "آپلود شده",
    "failed": "ناموفق",
}

EDITABLE = ("pending", "recorded", "uploaded", "failed")


class ChangeEpisodeStatus(StatesGroup):
    selecting_episode = State()
    selecting_new_status = State()


@router.callback_query(F.data.startswith("list_parts:"))
async def list_parts_callback(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer()
        return
    rec_user_id = int(parts[1])
    course_code = parts[2]

    async with async_session() as session:
        result = await session.execute(
            select(RecordedEpisode)
            .where(
                RecordedEpisode.rec_user_id == rec_user_id,
                RecordedEpisode.course_code == course_code,
            )
            .order_by(RecordedEpisode.episode_number.asc())
        )
        episodes = result.scalars().all()

    if not episodes:
        await callback.message.answer("هنوز قسمتی برای این درس ثبت نشده است.")
        await callback.answer()
        return

    # Build a readable summary
    lines = []
    for ep in episodes:
        label = STATUS_LABELS.get(ep.status, ep.status)
        lines.append(f"{ep.episode_number}. {ep.title} [{label}]")

    message_text = "📑 قسمت‌ها\n\n" + "\n".join(lines)

    # Inline keyboard: each episode becomes a button (to select for status change)
    keyboard_buttons = []
    for ep in episodes:
        callback_data = f"change_status:{ep.id}"
        keyboard_buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{ep.episode_number}. {ep.title}", callback_data=callback_data
                )
            ]
        )
    # Cancel/back button
    keyboard_buttons.append(
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data="cancel_change_status")]
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)

    await state.set_state(ChangeEpisodeStatus.selecting_episode)
    await state.update_data(rec_user_id=rec_user_id, course_code=course_code)
    await callback.message.answer(message_text, reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data == "cancel_change_status", ChangeEpisodeStatus.selecting_episode)
@router.callback_query(F.data == "cancel_change_status", ChangeEpisodeStatus.selecting_new_status)
async def cancel_change_status(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("لغو شد.", reply_markup=recording_menu)
    await callback.answer()


@router.callback_query(F.data.startswith("change_status:"), ChangeEpisodeStatus.selecting_episode)
async def select_episode_for_status_change(callback: CallbackQuery, state: FSMContext):
    episode_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        episode = await session.get(RecordedEpisode, episode_id)
        if not episode:
            await callback.answer("Episode not found.", show_alert=True)
            return

    await state.update_data(episode_id=episode_id)
    await state.set_state(ChangeEpisodeStatus.selecting_new_status)

    current_label = STATUS_LABELS.get(episode.status, episode.status)

    message_text = (
        f"*Episode:* {episode.title}\n*Current status:* {current_label}\nSelect new status:"
    )

    # Offer common statuses (excluding transient ones like recording/uploading)
    available = EDITABLE
    buttons = []
    for s in available:
        label = STATUS_LABELS.get(s, s)
        callback_data = f"set_status:{episode_id}:{s}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=callback_data)])
    buttons.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="cancel_change_status")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

    await callback.message.answer(message_text, reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data.startswith("set_status:"), ChangeEpisodeStatus.selecting_new_status)
async def set_episode_status(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer("Invalid data.", show_alert=True)
        return
    episode_id = int(parts[1])
    new_status = parts[2]
    if new_status not in EDITABLE or (await state.get_data()).get("episode_id") != episode_id:
        await callback.answer("درخواست معتبر نیست.", show_alert=True)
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
            await callback.answer("در حال ضبط یا آپلود است.", show_alert=True)
            return
        await session.commit()

    await state.clear()
    status_label = STATUS_LABELS[new_status]
    await callback.message.answer(
        f"✅ وضعیت به «{status_label}» تغییر کرد.", reply_markup=recording_menu
    )
    await callback.answer()
