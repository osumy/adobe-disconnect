import json
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

from adobe_disconnect.recording.settings import (
    get_effective_config,
    load_default_config,
    update_defaults,
    validate,
)
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecUserCourse
from adobe_disconnect.telegram.keyboards import recording_menu

router = Router()
log = logging.getLogger(__name__)


class DefaultConfig(StatesGroup):
    waiting_for_json = State()


class CourseConfig(StatesGroup):
    waiting_for_json = State()


@router.message(F.text == "Default Config")
async def show_default_config(message: Message, state: FSMContext):
    cfg = load_default_config()
    text = (
        "⚙️ Current default recording settings:\n"
        f"Resolution: {cfg['resolution']}\n"
        f"Framerate: {cfg['framerate']}\n"
        f"CRF: {cfg['crf']}\n"
        f"Audio bitrate: {cfg['audio_bitrate']}\n\n"
        'Send a JSON string like {"resolution":"1920x1080", "framerate":10} to update.'
    )
    await message.answer(text, reply_markup=ReplyKeyboardRemove())
    await state.set_state(DefaultConfig.waiting_for_json)


@router.message(DefaultConfig.waiting_for_json)
async def update_default_config(message: Message, state: FSMContext):
    try:
        new_cfg = validate(json.loads(message.text))
        update_defaults(new_cfg)
        await message.answer("✅ Default recording config updated.", reply_markup=recording_menu)
    except (TypeError, ValueError) as e:
        await message.answer(f"❌ Invalid JSON. Error: {e}")
    finally:
        await state.clear()


@router.callback_query(F.data.startswith("config_course:"))
async def course_config_callback(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer()
        return
    rec_user_id = int(parts[1])
    course_code = parts[2]

    async with async_session() as session:
        assignment = await session.get(RecUserCourse, (rec_user_id, course_code))
        if not assignment:
            await callback.answer("Assignment not found.", show_alert=True)
            return

    effective = get_effective_config(assignment)
    text = (
        f"⚙️ Config for this course:\n"
        f"Resolution: {effective.get('resolution')}\n"
        f"Framerate: {effective.get('framerate')}\n"
        f"CRF: {effective.get('crf')}\n"
        f"Audio bitrate: {effective.get('audio_bitrate')}\n\n"
        'Send a JSON to override (e.g., {"resolution":"1920x1080"}). '
        "Send an empty object {} to reset to defaults."
    )
    await state.set_state(CourseConfig.waiting_for_json)
    await state.update_data(rec_user_id=rec_user_id, course_code=course_code)
    await callback.message.answer(text, reply_markup=ReplyKeyboardRemove())
    await callback.answer()


@router.message(CourseConfig.waiting_for_json)
async def update_course_config(message: Message, state: FSMContext):
    data = await state.get_data()
    rec_user_id = data["rec_user_id"]
    course_code = data["course_code"]

    try:
        new_cfg = validate(json.loads(message.text))
        async with async_session() as session:
            assignment = await session.get(RecUserCourse, (rec_user_id, course_code))
            if assignment:
                assignment.recording_config = json.dumps(new_cfg) if new_cfg else None
                await session.commit()
        await message.answer("✅ Course config updated.", reply_markup=recording_menu)
    except (TypeError, ValueError) as e:
        await message.answer(f"❌ Error: {e}")
    finally:
        await state.clear()
