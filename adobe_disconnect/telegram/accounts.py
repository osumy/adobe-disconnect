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

from adobe_disconnect.lms.client import fetch_full_name
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecUser
from adobe_disconnect.telegram.keyboards import (
    major_selection_kb,
    recording_menu,
)

from .keyboards import MAJORS

router = Router()
log = logging.getLogger(__name__)


class AddAccount(StatesGroup):
    waiting_username = State()
    waiting_password = State()
    waiting_major = State()


@router.message(F.text == "➕ افزودن اکانت")
async def add_account_start(message: Message, state: FSMContext):
    await state.set_state(AddAccount.waiting_username)
    await message.answer(
        "📝 لطفاً نام کاربری سامانه LMS خود را وارد کنید:", reply_markup=ReplyKeyboardRemove()
    )


@router.message(AddAccount.waiting_username, F.text)
async def process_username(message: Message, state: FSMContext):
    await state.update_data(username=message.text)
    await state.set_state(AddAccount.waiting_password)
    await message.answer("🔒 حالا رمز عبور سامانه LMS خود را وارد کنید:")


@router.message(AddAccount.waiting_password, F.text)
async def process_password(message: Message, state: FSMContext):
    await state.update_data(password=message.text)
    await state.set_state(AddAccount.waiting_major)
    try:
        await message.delete()
    except TelegramAPIError:
        await message.answer("پیام حاوی رمز را از گفت‌وگو حذف کنید.")
    await message.answer("🎓 لطفاً رشته خود را انتخاب کنید:", reply_markup=major_selection_kb())


@router.callback_query(AddAccount.waiting_major, F.data.startswith("major:"))
async def process_major(callback: CallbackQuery, state: FSMContext):
    try:
        await callback.answer("⏳ در حال اتصال به سامانه LMS...")
    except Exception as e:
        log.warning(f"Could not answer callback: {e}")

    major_id = int(callback.data.split(":")[1])
    data = await state.get_data()
    username = data["username"]
    password = data["password"]
    domain = "lms1.sbu.ac.ir"
    try:
        full_name = await asyncio.to_thread(fetch_full_name, domain, username, password)
    except Exception as e:
        log.error(f"Failed to fetch full name: {e}")
        await callback.message.answer("❌ خطا در دریافت اطلاعات از سامانه. لطفاً دوباره تلاش کنید.")
        await state.clear()
        return

    async with async_session() as session:
        new_user = RecUser(
            username=username, password=password, full_name=full_name, major_id=major_id
        )
        session.add(new_user)
        try:
            await session.commit()
        except IntegrityError:
            await state.clear()
            await callback.message.answer("این حساب قبلاً ثبت شده است.", reply_markup=recording_menu)
            return

    await callback.message.answer(
        f"✅ اکانت با موفقیت اضافه شد!\n👤 نام: {full_name}\n🎓 رشته: {MAJORS.get(major_id, 'نامشخص')}",
        reply_markup=recording_menu,
    )
    await state.clear()


@router.message(F.text == "📋 لیست اکانت‌ها")
async def list_accounts(message: Message):
    async with async_session() as session:
        result = await session.execute(select(RecUser))
        users = result.scalars().all()
    if not users:
        await message.answer("📋 هیچ اکانتی ثبت نشده. ابتدا یک اکانت اضافه کنید.")
        return
    text = "📋 لیست اکانت‌های ضبط:\n\n"
    for u in users:
        major = MAJORS.get(u.major_id, "نامشخص")
        text += f"• {u.full_name} - {major}\n"
    await message.answer(text)
