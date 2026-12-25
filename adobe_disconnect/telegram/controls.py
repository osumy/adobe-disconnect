import logging

from aiogram import F, Router
from aiogram.types import (
    Message,
)

from adobe_disconnect.recording.worker import request_resume, request_skip, request_stop
from adobe_disconnect.telegram.keyboards import (
    recording_control_kb,
    recording_menu,
)

router = Router()
log = logging.getLogger(__name__)


@router.message(F.text == "🎛 مدیریت ضبط")
async def show_recording_control_warning(message: Message):
    await message.answer(
        "⚠️ هشدار جدی!\n\n"
        "بدون هماهنگی با سایر کاربران به هیچ وجه از دکمه‌های Stop و Skip و Start استفاده نکنید.\n"
        "این عملیات تمام چرخه ضبط را برای تمامی دروس تحت تأثیر قرار می‌دهد.\n\n"
        "آیا مطمئن هستید که می‌خواهید ادامه دهید؟",
        reply_markup=recording_control_kb,
    )


@router.message(F.text == "Stop Recording")
async def stop_recording_handler(message: Message):
    await request_stop()
    await message.answer(
        "✅ Recording stopped. The episode has been reset to pending and the recorder is paused.\n"
        "Press Start Recording to resume.",
        reply_markup=recording_control_kb,
    )


@router.message(F.text == "Skip Recording")
async def skip_recording_handler(message: Message):
    await request_skip()
    await message.answer(
        "✅ Current recording skipped. The episode has been reset to pending.\n"
        "Recorder will continue with the next episode.",
        reply_markup=recording_control_kb,
    )


@router.message(F.text == "Start Recording")
async def start_recording_handler(message: Message):
    request_resume()
    await message.answer(
        "✅ Recording resumed. The bot will continue picking up pending episodes.",
        reply_markup=recording_menu,
    )
