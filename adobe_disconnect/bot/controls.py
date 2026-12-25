import logging

from aiogram import F, Router
from aiogram.types import (
    Message,
)

from adobe_disconnect.bot.keyboards import (
    recording_control_kb,
    recording_menu,
)
from adobe_disconnect.recording.control import control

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
    control.stop()
    await message.answer(
        "⏸ توقف درخواست شد. برای ادامه Start Recording را بزنید.", reply_markup=recording_control_kb
    )


@router.message(F.text == "Skip Recording")
async def skip_recording_handler(message: Message):
    if control.current is None:
        await message.answer("در حال حاضر ضبطی در جریان نیست.", reply_markup=recording_control_kb)
        return
    control.skip()
    await message.answer(
        "ضبط فعلی متوقف می‌شود و این قسمت برای نوبت بعد در صف می‌ماند.",
        reply_markup=recording_control_kb,
    )


@router.message(F.text == "Start Recording")
async def start_recording_handler(message: Message):
    control.resume()
    await message.answer("▶️ پردازش صف ضبط از سر گرفته شد.", reply_markup=recording_menu)
