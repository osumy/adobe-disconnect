import asyncio
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    Message,
    ReplyKeyboardRemove,
)
from sqlalchemy import select, text

from adobe_disconnect.lms.client import fetch_course_list, fetch_online_class_id
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import Course, RecUser, RecUserCourse
from adobe_disconnect.telegram.keyboards import (
    account_list_kb,
    course_list_kb,
    recording_menu,
)

router = Router()
log = logging.getLogger(__name__)


class CourseTitle(StatesGroup):
    selecting_course = State()
    waiting_for_title = State()


class CourseTags(StatesGroup):
    waiting_for_tags = State()


@router.message(F.text == "📚 انتخاب درس")
async def select_course_start(message: Message):
    async with async_session() as session:
        result = await session.execute(select(RecUser))
        users = result.scalars().all()
    if not users:
        await message.answer("📋 هیچ اکانتی ثبت نشده. ابتدا یک اکانت اضافه کنید.")
        return
    keyboard = account_list_kb(users)
    await message.answer(
        "🎓 یک حساب کاربری را برای دریافت لیست درس‌ها انتخاب کنید:", reply_markup=keyboard
    )


@router.callback_query(F.data.startswith("select_account:"))
async def select_account_callback(callback: CallbackQuery, state: FSMContext):
    try:
        await callback.answer("⏳ در حال اتصال به سامانه LMS...")
    except Exception as e:
        log.warning(f"Could not answer callback: {e}")

    rec_user_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        rec_user = await session.get(RecUser, rec_user_id)
    if not rec_user:
        await callback.message.answer("حساب کاربری یافت نشد.")
        return

    try:
        courses = await asyncio.to_thread(fetch_course_list, rec_user.username)
    except Exception as e:
        log.error(f"Fetch course list error: {e}")
        await callback.message.answer(f"❌ خطا در دریافت لیست درس‌ها:\n{e}")
        return
    if not courses:
        await callback.message.answer("📚 هیچ درسی برای این حساب یافت نشد.")
        return

    keyboard = course_list_kb(courses)
    await callback.message.answer(
        f"📚 درس‌های {rec_user.full_name}:\nروی درس مورد نظر کلیک کنید.", reply_markup=keyboard
    )

    await state.set_data({"rec_user_id": rec_user_id, "courses": {c["code"]: c for c in courses}})
    await state.set_state(CourseTitle.selecting_course)


@router.callback_query(CourseTitle.selecting_course, F.data.startswith("course_select:"))
async def select_course(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    code = callback.data.split(":", 1)[1]
    info = data["courses"].get(code)
    if not info:
        await callback.message.answer("درس در فهرست این حساب نیست.")
        return
    async with async_session() as session:
        user = await session.get(RecUser, data["rec_user_id"])
        existing = await session.scalar(
            select(RecUserCourse).where(RecUserCourse.course_code == code)
        )
        if existing or not user:
            await callback.message.answer("این درس قبلاً انتخاب شده یا حساب در دسترس نیست.")
            return
        course = await session.get(Course, code)
        if not course or not course.online_class_id:
            try:
                online_id = await asyncio.to_thread(
                    fetch_online_class_id,
                    info["domain"],
                    user.username,
                    user.password,
                    info["course_page_id"],
                )
            except Exception:
                await callback.message.answer("شناسه کلاس آنلاین دریافت نشد.")
                return
            if not course:
                course = Course(**info)
                session.add(course)
            course.online_class_id = online_id
            await session.commit()
    await state.set_data({"rec_user_id": user.id, "course_code": code, "course_info": info})
    await state.set_state(CourseTitle.waiting_for_title)
    await callback.message.answer(
        "عنوان دلخواه درس برای انتشار در نماشا را وارد کنید.", reply_markup=ReplyKeyboardRemove()
    )


@router.message(CourseTitle.waiting_for_title, F.text)
async def process_custom_title(message: Message, state: FSMContext):
    if not message.text.strip():
        return
    await state.update_data(title_prefix=message.text.strip())
    await state.set_state(CourseTags.waiting_for_tags)
    await message.answer("حداقل سه برچسب، هر کدام در یک خط، بنویسید.")


@router.message(CourseTags.waiting_for_tags, F.text)
async def process_tags(message: Message, state: FSMContext):
    data = await state.get_data()
    raw_text = message.text
    tags = [line.strip() for line in raw_text.split("\n") if line.strip()]
    if len(tags) < 3:
        await message.answer(
            "⚠️ باید حداقل سه تگ وارد کنید. لطفاً مجدداً تگ‌ها را هر کدام در یک خط بفرستید."
        )
        return

    tags_str = ",".join(tags)

    async with async_session() as session:
        # Serialize the final eligibility check across operators on SQLite.
        await session.execute(text("BEGIN IMMEDIATE"))
        if await session.scalar(
            select(RecUserCourse).where(RecUserCourse.course_code == data["course_code"])
        ):
            await state.clear()
            await message.answer("این درس قبلاً انتخاب شده است.", reply_markup=recording_menu)
            return
        assignment = RecUserCourse(
            rec_user_id=data["rec_user_id"],
            course_code=data["course_code"],
            title_prefix=data["title_prefix"],
            tags=tags_str,
        )
        session.add(assignment)
        await session.commit()

    await message.answer(
        f"✅ درس *{data['course_info']['name']}* با عنوان «{data['title_prefix']}» "
        f" به حساب کاربری مورد نظر اختصاص یافت.",
        reply_markup=recording_menu,
    )
    await state.clear()
