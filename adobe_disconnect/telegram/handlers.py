import json
import logging
import os
import threading
import time
from adobe_disconnect.config import config
from sqlalchemy import update
from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, CallbackQuery, ReplyKeyboardRemove
from sqlalchemy import select
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecUser, Course, RecUserCourse, RecordedEpisode
from adobe_disconnect.telegram.keyboards import (recording_menu, major_selection_kb, 
                       account_list_kb, course_list_kb, recording_control_kb,
                       manage_course_actions_kb, manage_courses_list_kb)
from adobe_disconnect.lms.client import fetch_full_name, fetch_course_list, fetch_online_class_id
from adobe_disconnect.recording.worker import DEFAULT_CONFIG_PATH, load_default_config, request_stop, request_skip, request_resume


router = Router()
log = logging.getLogger("handlers")

# temp
user_selected_account = {}   # {telegram_user_id: rec_user_id}
pending_course_assignment = {}  # user_id -> dict with course_code, rec_user_id, course_info


# ---------- FSM for Add Account ----------
class AddAccount(StatesGroup):
    waiting_username = State()
    waiting_password = State()
    waiting_major = State()

class CourseTitle(StatesGroup):
    waiting_for_title = State()

class CourseTags(StatesGroup):
    waiting_for_tags = State()

class ChangeEpisodeStatus(StatesGroup):
    selecting_episode = State()
    selecting_new_status = State()

class DefaultConfig(StatesGroup):
    waiting_for_json = State()

class CourseConfig(StatesGroup):
    waiting_for_json = State()

# ---------- /start ----------
@router.message(Command("start"))
async def start_cmd(message: Message):
    await message.answer(
        f"سلام {message.from_user.first_name}! 👋\nبه Adobe Disconnect خوش اومدی.\n"
        "از منوی زیر می‌تونی ضبط کلاس‌ها رو مدیریت کنی:",
        reply_markup=recording_menu,
    )

# ================== ADD ACCOUNT ==================
@router.message(F.text == "➕ افزودن اکانت")
async def add_account_start(message: Message, state: FSMContext):
    await state.set_state(AddAccount.waiting_username)
    await message.answer("📝 لطفاً نام کاربری سامانه LMS خود را وارد کنید:", reply_markup=ReplyKeyboardRemove())

@router.message(AddAccount.waiting_username)
async def process_username(message: Message, state: FSMContext):
    await state.update_data(username=message.text)
    await state.set_state(AddAccount.waiting_password)
    await message.answer("🔒 حالا رمز عبور سامانه LMS خود را وارد کنید:")

@router.message(AddAccount.waiting_password)
async def process_password(message: Message, state: FSMContext, bot: Bot):
    await state.update_data(password=message.text)
    await state.set_state(AddAccount.waiting_major)
    await bot.delete_message(chat_id=message.chat.id, message_id=message.message_id)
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
        full_name = fetch_full_name(domain, username, password)
    except Exception as e:
        log.error(f"Failed to fetch full name: {e}")
        await callback.message.answer("❌ خطا در دریافت اطلاعات از سامانه. لطفاً دوباره تلاش کنید.")
        await state.clear()
        return

    async with async_session() as session:
        new_user = RecUser(username=username, password=password, full_name=full_name, major_id=major_id)
        session.add(new_user)
        await session.commit()

    major_names = {0: "علوم کامپیوتر", 1: "ریاضی", 2: "آمار", 3: "بیم سنجی"}
    await callback.message.answer(
        f"✅ اکانت با موفقیت اضافه شد!\n👤 نام: {full_name}\n🎓 رشته: {major_names.get(major_id, 'نامشخص')}",
        reply_markup=recording_menu,
    )
    try:
        await callback.answer()
    except Exception as e:
        log.warning(f"Could not answer final callback: {e}")
    await state.clear()

# ================== LIST ACCOUNTS ==================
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
        major = {0: "علوم کامپیوتر", 1: "ریاضی", 2: "آمار", 3: "بیم سنجی"}.get(u.major_id, "نامشخص")
        text += f"• {u.full_name} - {major}\n"
    await message.answer(text)

# ================== SELECT COURSE ==================
@router.message(F.text == "📚 انتخاب درس")
async def select_course_start(message: Message):
    async with async_session() as session:
        result = await session.execute(select(RecUser))
        users = result.scalars().all()
    if not users:
        await message.answer("📋 هیچ اکانتی ثبت نشده. ابتدا یک اکانت اضافه کنید.")
        return
    keyboard = account_list_kb(users)
    await message.answer("🎓 یک حساب کاربری را برای دریافت لیست درس‌ها انتخاب کنید:", reply_markup=keyboard)

@router.callback_query(F.data.startswith("select_account:"))
async def select_account_callback(callback: CallbackQuery):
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
        courses = fetch_course_list(rec_user.username)
    except Exception as e:
        log.error(f"Fetch course list error: {e}")
        await callback.message.answer(f"❌ خطا در دریافت لیست درس‌ها:\n{e}")
        return
    if not courses:
        await callback.message.answer("📚 هیچ درسی برای این حساب یافت نشد.")
        return

    keyboard = course_list_kb(courses)
    await callback.message.answer(
        f"📚 درس‌های {rec_user.full_name}:\nروی درس مورد نظر کلیک کنید.",
        reply_markup=keyboard
    )
    user_selected_account[callback.from_user.id] = rec_user_id

@router.callback_query(F.data.startswith("course_select:"))
async def course_select_callback(callback: CallbackQuery, state: FSMContext):
    try:
        await callback.answer()
    except Exception as e:
        log.warning(f"Could not answer callback (maybe expired): {e}")

    course_code = callback.data.split(":", 1)[1]
    user_id = callback.from_user.id
    rec_user_id = user_selected_account.pop(user_id, None)
    if not rec_user_id:
        await callback.message.answer("جلسه منقضی شده. لطفاً دوباره از منو شروع کنید.")
        return

    async with async_session() as session:
        # Check if already assigned
        existing = await session.execute(
            select(RecUserCourse).where(RecUserCourse.course_code == course_code)
        )
        existing = existing.scalar_one_or_none()
        if existing:
            assignee = await session.get(RecUser, existing.rec_user_id)
            if assignee.id == rec_user_id:
                await callback.message.answer("📌 این درس را قبلاً خودتان گردن گرفته‌اید!")
            else:
                await callback.message.answer(f"⛔ این درس قبلاً توسط {assignee.full_name} گردن گرفته شده است.")
            try:
                await callback.answer()
            except Exception:
                pass
            return

        rec_user = await session.get(RecUser, rec_user_id)
        if not rec_user:
            await callback.message.answer("❌ اطلاعات حساب یافت نشد.")
            try:
                await callback.answer()
            except Exception:
                pass
            return

        # Ensure Course exists in DB (or fetch its details)
        course_db = await session.get(Course, course_code)
        if not course_db:
            try:
                courses = fetch_course_list(rec_user.username)
            except Exception as e:
                await callback.message.answer(f"❌ خطا در دریافت اطلاعات درس:\n{e}")
                try:
                    await callback.answer()
                except Exception:
                    pass
                return
            course_info = next((c for c in courses if c["code"] == course_code), None)
            if not course_info:
                await callback.message.answer("❌ درس مورد نظر در لیست دریافت‌شده یافت نشد.")
                try:
                    await callback.answer()
                except Exception:
                    pass
                return
            try:
                oid = fetch_online_class_id(course_info["domain"], rec_user.username,
                                           rec_user.password, course_info["course_page_id"])
            except Exception as e:
                await callback.message.answer(f"❌ خطا در دریافت شناسه کلاس آنلاین:\n{e}")
                try:
                    await callback.answer()
                except Exception:
                    pass
                return
            course_db = Course(
                code=course_info["code"],
                name=course_info["name"],
                domain=course_info["domain"],
                course_page_id=course_info["course_page_id"],
                online_class_id=oid,
            )
            session.add(course_db)
            await session.commit()
            course_info = {
                "code": course_db.code,
                "name": course_db.name,
                "domain": course_db.domain,
                "course_page_id": course_db.course_page_id,
                "online_class_id": course_db.online_class_id,
            }
        else:
            course_info = {
                "code": course_db.code,
                "name": course_db.name,
                "domain": course_db.domain,
                "course_page_id": course_db.course_page_id,
                "online_class_id": course_db.online_class_id,
            }

        # Store pending assignment and ask for custom title
        pending_course_assignment[user_id] = {
            "rec_user_id": rec_user_id,
            "course_code": course_code,
            "course_info": course_info,
        }
        await state.set_state(CourseTitle.waiting_for_title)
        await callback.message.answer(
            "📝 لطفاً عنوان دلخواه خود را برای این درس وارد کنید "
            "(مثلاً: مبانی علوم داده دکتر خردپیشه).\n"
            "این عنوان در نام قسمت‌های ضبط‌شده (برای آپلود در آپارات) استفاده می‌شود.",
            reply_markup=ReplyKeyboardRemove(),
        )

@router.message(CourseTitle.waiting_for_title)
async def process_custom_title(message: Message, state: FSMContext):
    title = message.text.strip()
    user_id = message.from_user.id
    data = pending_course_assignment.get(user_id)
    if not data:
        await message.answer("⏰ جلسه منقضی شد. لطفاً دوباره شروع کنید.")
        await state.clear()
        return

    # ذخیره عنوان در دیکشنری موقت
    data["title_prefix"] = title
    await state.set_state(CourseTags.waiting_for_tags)
    await message.answer(
        "🏷 لطفاً حداقل سه تگ برای ویدیوهای این درس وارد کنید.\n"
        "هر تگ را در یک خط جداگانه بنویسید (کاراکتر آندرلاین _ مجاز نیست هرچند میتوانید در صورت چند کلمه بودن با فاصله جدا کنید.).\n\n"
        "مثال:\n"
        "برنامه نویسی\n"
        "جاوا\n"
        "شی گرایی",
        reply_markup=ReplyKeyboardRemove(),
    )
@router.message(CourseTags.waiting_for_tags)
async def process_tags(message: Message, state: FSMContext):
    raw_text = message.text.strip()
    user_id = message.from_user.id
    data = pending_course_assignment.pop(user_id, None)
    if not data:
        await message.answer("⏰ جلسه منقضی شد. لطفاً دوباره شروع کنید.")
        await state.clear()
        return

    tags = [line.strip() for line in raw_text.split("\n") if line.strip()]
    if len(tags) < 3:
        await message.answer(
            "⚠️ باید حداقل سه تگ وارد کنید. لطفاً مجدداً تگ‌ها را هر کدام در یک خط بفرستید."
        )
        pending_course_assignment[user_id] = data
        return

    tags_str = ",".join(tags)

    async with async_session() as session:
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

# ================== MANAGE COURSES ==================
@router.message(F.text == "⚙️ مدیریت درس‌ها")
async def manage_courses(message: Message):
    async with async_session() as session:
        result = await session.execute(
            select(RecUserCourse, RecUser.full_name, Course.name)
            .join(RecUser, RecUserCourse.rec_user_id == RecUser.id)
            .join(Course, RecUserCourse.course_code == Course.code)
        )
        rows = result.all()
    if not rows:
        await message.answer("📋 هیچ درسی به هیچ حسابی اختصاص داده نشده است.")
        return
    assignments = []
    for row in rows:
        rec_user_course = row[0]
        rec_name = row[1]
        course_name = row[2]
        label = f"{course_name} - {rec_name}"
        assignments.append((rec_user_course.rec_user_id, rec_user_course.course_code, label))
    keyboard = manage_courses_list_kb(assignments)
    await message.answer("⚙️ مدیریت درس‌ها (برای حذف یا دیدن بخش‌ها کلیک کنید):", reply_markup=keyboard)

@router.callback_query(F.data.startswith("manage_course:"))
async def manage_course_callback(callback: CallbackQuery):
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer()
        return
    rec_user_id = int(parts[1])
    course_code = parts[2]
    await callback.message.answer("عملیات مورد نظر را انتخاب کنید:",
                                  reply_markup=manage_course_actions_kb(rec_user_id, course_code))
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
                RecUserCourse.rec_user_id == rec_user_id,
                RecUserCourse.course_code == course_code
            )
        )
        assignment = result.scalar_one_or_none()
        if not assignment:
            await callback.answer("این ارتباط قبلاً حذف شده است.", show_alert=True)
            return
        await session.delete(assignment)
        await session.commit()
    await callback.answer("✅ ارتباط حذف شد.")

# ================== LIST PARTS & CHANGE STATUS ==================
@router.callback_query(F.data.startswith("list_parts:"))
async def list_parts_callback(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer()
        return
    rec_user_id = int(parts[1])
    course_code = parts[2]

    async with async_session() as session:
        result = await session.execute(
            select(RecordedEpisode)
            .where(
                RecordedEpisode.rec_user_id == rec_user_id,
                RecordedEpisode.course_code == course_code
            )
            .order_by(RecordedEpisode.episode_number.asc())
        )
        episodes = result.scalars().all()

    if not episodes:
        await callback.message.answer("📑 No episodes found for this course.")
        await callback.answer()
        return

    # Build a readable summary
    status_labels = {
        "pending": "در انتظار",
        "recording": "در حال ضبط",
        "recorded": "ضبط شده",
        "uploading": "در حال آپلود",
        "uploaded": "آپلود شده",
        "failed": "ناموفق"
    }
    lines = []
    for ep in episodes:
        label = status_labels.get(ep.status, ep.status)
        lines.append(f"{ep.episode_number}. {ep.title} [{label}]")

    message_text = "📑 **Episode list:**\n\n" + "\n".join(lines)

    # Inline keyboard: each episode becomes a button (to select for status change)
    keyboard_buttons = []
    for ep in episodes:
        callback_data = f"change_status:{ep.id}"
        keyboard_buttons.append([InlineKeyboardButton(
            text=f"{ep.episode_number}. {ep.title}",
            callback_data=callback_data
        )])
    # Cancel/back button
    keyboard_buttons.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="cancel_change_status")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)

    await state.set_state(ChangeEpisodeStatus.selecting_episode)
    await state.update_data(rec_user_id=rec_user_id, course_code=course_code)
    await callback.message.answer(message_text, reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data == "cancel_change_status", ChangeEpisodeStatus.selecting_episode)
@router.callback_query(F.data == "cancel_change_status", ChangeEpisodeStatus.selecting_new_status)
async def cancel_change_status(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("❌ Canceled.", reply_markup=recording_menu)
    await callback.answer()


@router.callback_query(F.data.startswith("change_status:"), ChangeEpisodeStatus.selecting_episode)
async def select_episode_for_status_change(callback: CallbackQuery, state: FSMContext):
    episode_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        episode = await session.get(RecordedEpisode, episode_id)
        if not episode:
            await callback.answer("Episode not found.", show_alert=True)
            return

    await state.update_data(episode_id=episode_id)
    await state.set_state(ChangeEpisodeStatus.selecting_new_status)

    status_labels = {
        "pending": "در انتظار",
        "recording": "در حال ضبط",
        "recorded": "ضبط شده",
        "uploading": "در حال آپلود",
        "uploaded": "آپلود شده",
        "failed": "ناموفق"
    }
    current_label = status_labels.get(episode.status, episode.status)

    message_text = (
        f"*Episode:* {episode.title}\n"
        f"*Current status:* {current_label}\n"
        "Select new status:"
    )

    # Offer common statuses (excluding transient ones like recording/uploading)
    available = ["pending", "recorded", "uploaded", "failed"]
    buttons = []
    for s in available:
        label = status_labels.get(s, s)
        callback_data = f"set_status:{episode_id}:{s}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=callback_data)])
    buttons.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="cancel_change_status")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

    await callback.message.answer(message_text, reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data.startswith("set_status:"), ChangeEpisodeStatus.selecting_new_status)
async def set_episode_status(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer("Invalid data.", show_alert=True)
        return
    episode_id = int(parts[1])
    new_status = parts[2]

    async with async_session() as session:
        episode = await session.get(RecordedEpisode, episode_id)
        if not episode:
            await callback.answer("Episode not found.", show_alert=True)
            return
        await session.execute(
            update(RecordedEpisode)
            .where(RecordedEpisode.id == episode_id)
            .values(status=new_status)
        )
        await session.commit()

    await state.clear()
    status_label = {
        "pending": "در انتظار",
        "recorded": "ضبط شده",
        "uploaded": "آپلود شده",
        "failed": "ناموفق"
    }.get(new_status, new_status)
    await callback.message.answer(
        f"✅ Status updated to **{status_label}**.",
        reply_markup=recording_menu
    )
    await callback.answer()


# ================== RECORDING CONTROL ==================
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

@router.message(F.text == "Default Config")
async def show_default_config(message: Message, state: FSMContext):
    cfg = load_default_config()
    text = (
        "⚙️ Current default recording settings:\n"
        f"Resolution: {cfg['resolution']}\n"
        f"Framerate: {cfg['framerate']}\n"
        f"CRF: {cfg['crf']}\n"
        f"Audio bitrate: {cfg['audio_bitrate']}\n\n"
        "Send a JSON string like {\"resolution\":\"1920x1080\", \"framerate\":10} to update."
    )
    await message.answer(text, reply_markup=ReplyKeyboardRemove())
    await state.set_state(DefaultConfig.waiting_for_json)

@router.message(DefaultConfig.waiting_for_json)
async def update_default_config(message: Message, state: FSMContext):
    try:
        new_cfg = json.loads(message.text)
        # validate required keys
        for k in ("resolution", "framerate", "crf", "audio_bitrate"):
            if k in new_cfg:
                # keep existing defaults for missing keys
                pass
        current = load_default_config()
        current.update(new_cfg)
        with open(DEFAULT_CONFIG_PATH, "w") as f:
            json.dump(current, f, indent=4)
        await message.answer("✅ Default recording config updated.", reply_markup=recording_menu)
    except (json.JSONDecodeError, Exception) as e:
        await message.answer(f"❌ Invalid JSON. Error: {e}")
    finally:
        await state.clear()

@router.callback_query(F.data.startswith("config_course:"))
async def course_config_callback(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer()
        return
    rec_user_id = int(parts[1])
    course_code = parts[2]

    async with async_session() as session:
        assignment = await session.get(RecUserCourse, (rec_user_id, course_code))
        if not assignment:
            await callback.answer("Assignment not found.", show_alert=True)
            return

    current_config = assignment.recording_config or "{}"
    try:
        cfg = json.loads(current_config)
    except json.JSONDecodeError:
        cfg = {}

    defaults = load_default_config()
    # Show current effective config (merged)
    effective = defaults.copy()
    effective.update(cfg)

    text = (
        f"⚙️ Config for this course:\n"
        f"Resolution: {effective.get('resolution')}\n"
        f"Framerate: {effective.get('framerate')}\n"
        f"CRF: {effective.get('crf')}\n"
        f"Audio bitrate: {effective.get('audio_bitrate')}\n\n"
        "Send a JSON to override (e.g., {\"resolution\":\"1920x1080\"}). "
        "Send an empty object {} to reset to defaults."
    )
    await state.set_state(CourseConfig.waiting_for_json)
    await state.update_data(rec_user_id=rec_user_id, course_code=course_code)
    await callback.message.answer(text, reply_markup=ReplyKeyboardRemove())
    await callback.answer()

@router.message(CourseConfig.waiting_for_json)
async def update_course_config(message: Message, state: FSMContext):
    data = await state.get_data()
    rec_user_id = data["rec_user_id"]
    course_code = data["course_code"]

    try:
        new_cfg = json.loads(message.text)
        async with async_session() as session:
            assignment = await session.get(RecUserCourse, (rec_user_id, course_code))
            if assignment:
                assignment.recording_config = json.dumps(new_cfg) if new_cfg else None
                await session.commit()
        await message.answer("✅ Course config updated.", reply_markup=recording_menu)
    except (json.JSONDecodeError, Exception) as e:
        await message.answer(f"❌ Error: {e}")
    finally:
        await state.clear()

@router.message(F.text == "🔙 بازگشت")
async def back_to_recording_from_any(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is not None and current_state.startswith("ChangeEpisodeStatus"):
        await state.clear()
    await message.answer("📽 منوی ضبط کلاس‌ها", reply_markup=recording_menu)
