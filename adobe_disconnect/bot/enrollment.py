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

from adobe_disconnect.bot.keyboards import (
    account_list_kb,
    course_list_kb,
    recording_menu,
)
from adobe_disconnect.lms.client import fetch_course_list, fetch_online_class_id
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import Course, RecUser, RecUserCourse

router = Router()
log = logging.getLogger(__name__)


class CourseTitle(StatesGroup):
    selecting_course = State()
    waiting_for_title = State()


class CourseTags(StatesGroup):
    waiting_for_tags = State()


@router.message(F.text == "📚 Select Course")
async def select_course_start(message: Message):
    async with async_session() as session:
        result = await session.execute(select(RecUser))
        users = result.scalars().all()
    if not users:
        await message.answer("📋 Add an LMS account first.")
        return
    keyboard = account_list_kb(users)
    await message.answer("🎓 Choose an account to see its courses.", reply_markup=keyboard)


@router.callback_query(F.data.startswith("select_account:"))
async def select_account_callback(callback: CallbackQuery, state: FSMContext):
    try:
        await callback.answer("⏳ Connecting to the LMS…")
    except Exception as e:
        log.warning(f"Could not answer callback: {e}")

    rec_user_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        rec_user = await session.get(RecUser, rec_user_id)
    if not rec_user:
        await callback.message.answer("Account not found.")
        return

    try:
        courses = await asyncio.to_thread(fetch_course_list, rec_user.username)
    except Exception as e:
        log.error(f"Fetch course list error: {e}")
        await callback.message.answer("❌ Could not retrieve the course list.")
        return
    if not courses:
        await callback.message.answer("📚 No courses found for this account.")
        return

    keyboard = course_list_kb(courses)
    await callback.message.answer(
        f"📚 Courses for {rec_user.full_name}\nSelect a course.", reply_markup=keyboard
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
        await callback.message.answer("This course is unavailable for the selected account.")
        return
    async with async_session() as session:
        user = await session.get(RecUser, data["rec_user_id"])
        existing = await session.scalar(
            select(RecUserCourse).where(RecUserCourse.course_code == code)
        )
        if existing or not user:
            await callback.message.answer(
                "The course is already assigned or the account is unavailable."
            )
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
                await callback.message.answer("Could not find the online class ID.")
                return
            if not course:
                course = Course(**info)
                session.add(course)
            course.online_class_id = online_id
            await session.commit()
    await state.set_data({"rec_user_id": user.id, "course_code": code, "course_info": info})
    await state.set_state(CourseTitle.waiting_for_title)
    await callback.message.answer(
        "Enter the title to use for this course.", reply_markup=ReplyKeyboardRemove()
    )


@router.message(CourseTitle.waiting_for_title, F.text)
async def process_custom_title(message: Message, state: FSMContext):
    if not message.text.strip():
        return
    await state.update_data(title_prefix=message.text.strip())
    await state.set_state(CourseTags.waiting_for_tags)
    await message.answer("Enter at least three tags, one per line.")


@router.message(CourseTags.waiting_for_tags, F.text)
async def process_tags(message: Message, state: FSMContext):
    data = await state.get_data()
    raw_text = message.text
    tags = [line.strip() for line in raw_text.split("\n") if line.strip()]
    if len(tags) < 3:
        await message.answer("⚠️ Please send at least three tags, one per line.")
        return

    tags_str = ",".join(tags)

    async with async_session() as session:
        # Serialize the final eligibility check across operators on SQLite.
        await session.execute(text("BEGIN IMMEDIATE"))
        if await session.scalar(
            select(RecUserCourse).where(RecUserCourse.course_code == data["course_code"])
        ):
            await state.clear()
            await message.answer("This course is already assigned.", reply_markup=recording_menu)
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
        f"✅ Assigned {data['course_info']['name']} to the selected account "
        f"under the title {data['title_prefix']}.",
        reply_markup=recording_menu,
    )
    await state.clear()
