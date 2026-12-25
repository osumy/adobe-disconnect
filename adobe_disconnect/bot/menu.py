import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from adobe_disconnect.bot.keyboards import (
    recording_menu,
)

router = Router()
log = logging.getLogger(__name__)


@router.message(Command("start"))
async def start_cmd(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        f"Hello, {message.from_user.first_name}! 👋\nWelcome to Adobe Disconnect.\n"
        "Choose an option to manage your class recordings.",
        reply_markup=recording_menu,
    )


@router.message(Command("cancel"))
@router.message(F.text == "🔙 Back")
async def back_to_menu(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("📽 Recording menu", reply_markup=recording_menu)
