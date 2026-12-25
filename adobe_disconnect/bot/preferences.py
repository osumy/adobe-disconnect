import json
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

from adobe_disconnect.bot.keyboards import recording_menu
from adobe_disconnect.recording.settings import (
    get_effective_config,
    load_default_config,
    update_defaults,
    validate,
)
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecUserCourse

router = Router()
log = logging.getLogger(__name__)


class DefaultConfig(StatesGroup):
    waiting_for_json = State()


class CourseConfig(StatesGroup):
    waiting_for_json = State()


def describe(cfg: dict) -> str:
    return (
        f"ابعاد تصویر: {cfg['resolution']}\n"
        f"فریم در ثانیه: {cfg['framerate']}\n"
        f"CRF: {cfg['crf']}\n"
        f"نرخ بیت صدا: {cfg['audio_bitrate']}\n\n"
        'تغییرات را به صورت JSON بفرستید. نمونه\n{"resolution":"1920x1080","framerate":10}'
    )


@router.message(F.text == "Default Config")
async def show_default_config(message: Message, state: FSMContext):
    await message.answer(
        "⚙️ تنظیمات پیش‌فرض ضبط\n" + describe(load_default_config()),
        reply_markup=ReplyKeyboardRemove(),
    )
    await state.set_state(DefaultConfig.waiting_for_json)


@router.callback_query(F.data.startswith("config_course:"))
async def course_config_callback(callback: CallbackQuery, state: FSMContext):
    _, uid, code = callback.data.split(":")
    async with async_session() as session:
        assignment = await session.get(RecUserCourse, (int(uid), code))
        if not assignment:
            await callback.answer("درس پیدا نشد.", show_alert=True)
            return
    await state.set_data({"key": (int(uid), code)})
    await state.set_state(CourseConfig.waiting_for_json)
    text = (
        "⚙️ تنظیمات این درس\n"
        + describe(get_effective_config(assignment))
        + "\nبرای بازگشت به پیش‌فرض {} بفرستید."
    )
    await callback.message.answer(text, reply_markup=ReplyKeyboardRemove())
    await callback.answer()


@router.message(DefaultConfig.waiting_for_json, F.text)
@router.message(CourseConfig.waiting_for_json, F.text)
async def save_settings(message: Message, state: FSMContext):
    try:
        values = validate(json.loads(message.text))
    except ValueError as exc:
        await message.answer(f"تنظیمات نامعتبر است. دوباره تلاش کنید یا /cancel بفرستید.\n{exc}")
        return
    if await state.get_state() == DefaultConfig.waiting_for_json.state:
        update_defaults(values)
    else:
        key = (await state.get_data())["key"]
        async with async_session() as session:
            assignment = await session.get(RecUserCourse, key)
            if not assignment:
                await state.clear()
                await message.answer("درس پیدا نشد.", reply_markup=recording_menu)
                return
            assignment.recording_config = json.dumps(values) if values else None
            await session.commit()
    await state.clear()
    await message.answer("✅ تنظیمات ذخیره شد.", reply_markup=recording_menu)
