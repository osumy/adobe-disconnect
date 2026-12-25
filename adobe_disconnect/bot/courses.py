import logging

from aiogram import F, Router
from aiogram.types import (
    CallbackQuery,
    Message,
)
from sqlalchemy import select

from adobe_disconnect.bot.keyboards import manage_course_actions_kb, manage_courses_list_kb
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import Course, RecUser, RecUserCourse

router = Router()
log = logging.getLogger(__name__)


@router.message(F.text == "⚙️ Manage Courses")
async def manage_courses(message: Message):
    async with async_session() as session:
        result = await session.execute(
            select(RecUserCourse, RecUser.full_name, Course.name)
            .join(RecUser, RecUserCourse.rec_user_id == RecUser.id)
            .join(Course, RecUserCourse.course_code == Course.code)
        )
        rows = result.all()
    if not rows:
        await message.answer("📋 No courses are assigned yet.")
        return
    assignments = []
    for row in rows:
        rec_user_course = row[0]
        rec_name = row[1]
        course_name = row[2]
        label = f"{course_name} - {rec_name}"
        assignments.append((rec_user_course.rec_user_id, rec_user_course.course_code, label))
    keyboard = manage_courses_list_kb(assignments)
    await message.answer(
        "⚙️ Select a course to manage its episodes, settings or assignment.", reply_markup=keyboard
    )


@router.callback_query(F.data.startswith("manage_course:"))
async def manage_course_callback(callback: CallbackQuery):
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer()
        return
    rec_user_id = int(parts[1])
    course_code = parts[2]
    await callback.message.answer(
        "Choose a course action.",
        reply_markup=manage_course_actions_kb(rec_user_id, course_code),
    )
    try:
        await callback.answer()
    except Exception as e:
        log.warning(f"Could not answer callback (maybe expired): {e}")


@router.callback_query(F.data.startswith("delete_course:"))
async def delete_course(callback: CallbackQuery):
    parts = callback.data.split(":")
    if len(parts) != 3:
        return
    rec_user_id = int(parts[1])
    course_code = parts[2]
    async with async_session() as session:
        result = await session.execute(
            select(RecUserCourse).where(
                RecUserCourse.rec_user_id == rec_user_id, RecUserCourse.course_code == course_code
            )
        )
        assignment = result.scalar_one_or_none()
        if not assignment:
            await callback.answer("This assignment has already been removed.", show_alert=True)
            return
        await session.delete(assignment)
        await session.commit()
    await callback.answer("✅ Course assignment removed.")
