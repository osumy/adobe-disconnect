import asyncio
import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    Message,
    ReplyKeyboardRemove,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from adobe_disconnect.bot.keyboards import (
    major_selection_kb,
    recording_menu,
)
from adobe_disconnect.lms.client import fetch_full_name
from adobe_disconnect.storage.credentials import decrypt_password, encrypt_password
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecUser

from .keyboards import MAJORS

router = Router()
log = logging.getLogger(__name__)


class AddAccount(StatesGroup):
    waiting_username = State()
    waiting_password = State()
    waiting_major = State()


@router.message(F.text == "➕ Add Account")
async def add_account_start(message: Message, state: FSMContext):
    await state.set_state(AddAccount.waiting_username)
    await message.answer("📝 Enter your LMS username.", reply_markup=ReplyKeyboardRemove())


@router.message(AddAccount.waiting_username, F.text)
async def process_username(message: Message, state: FSMContext):
    await state.update_data(username=message.text)
    await state.set_state(AddAccount.waiting_password)
    await message.answer("🔒 Enter your LMS password. It will be encrypted before storage.")


@router.message(AddAccount.waiting_password, F.text)
async def process_password(message: Message, state: FSMContext):
    await state.update_data(password_token=encrypt_password(message.text))
    await state.set_state(AddAccount.waiting_major)
    try:
        await message.delete()
    except TelegramAPIError:
        await message.answer("Please delete the message containing your password.")
    await message.answer("🎓 Select your field of study.", reply_markup=major_selection_kb())


@router.callback_query(AddAccount.waiting_major, F.data.startswith("major:"))
async def process_major(callback: CallbackQuery, state: FSMContext):
    try:
        await callback.answer("⏳ Connecting to the LMS…")
    except Exception as e:
        log.warning(f"Could not answer callback: {e}")

    major_id = int(callback.data.split(":")[1])
    data = await state.get_data()
    username = data["username"]
    await state.clear()
    password = decrypt_password(data["password_token"])
    domain = "lms1.sbu.ac.ir"
    try:
        full_name = await asyncio.to_thread(fetch_full_name, domain, username, password)
    except Exception as e:
        log.warning("LMS profile lookup failed (%s)", type(e).__name__)
        await callback.message.answer(
            "❌ Could not load your LMS profile. Check your credentials and try again."
        )
        return

    async with async_session() as session:
        new_user = RecUser(
            username=username, password=password, full_name=full_name, major_id=major_id
        )
        session.add(new_user)
        try:
            await session.commit()
        except IntegrityError:
            await callback.message.answer(
                "This account is already registered.", reply_markup=recording_menu
            )
            return

    await callback.message.answer(
        f"✅ Account added.\n👤 Name: {full_name}\n🎓 Field: {MAJORS.get(major_id, 'Unknown')}",
        reply_markup=recording_menu,
    )


@router.message(F.text == "📋 Accounts")
async def list_accounts(message: Message):
    async with async_session() as session:
        result = await session.execute(select(RecUser))
        users = result.scalars().all()
    if not users:
        await message.answer("📋 Add an LMS account first.")
        return
    text = "📋 LMS accounts\n\n"
    for u in users:
        major = MAJORS.get(u.major_id, "Unknown")
        text += f"• {u.full_name} - {major}\n"
    await message.answer(text)
