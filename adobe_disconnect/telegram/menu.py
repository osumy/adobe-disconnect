import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from adobe_disconnect.telegram.keyboards import (
    recording_menu,
)

router = Router()
log = logging.getLogger(__name__)


@router.message(Command("start"))
async def start_cmd(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        f"سلام {message.from_user.first_name}! 👋\nبه Adobe Disconnect خوش اومدی.\n"
        "از منوی زیر می‌تونی ضبط کلاس‌ها رو مدیریت کنی:",
        reply_markup=recording_menu,
    )


@router.message(Command("cancel"))
@router.message(F.text == "🔙 بازگشت")
async def back_to_menu(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("📽 منوی ضبط کلاس‌ها", reply_markup=recording_menu)
