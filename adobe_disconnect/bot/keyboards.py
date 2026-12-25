from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

# ----- Reply Keyboard (Recording Menu) -----
recording_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📋 Accounts"), KeyboardButton(text="➕ Add Account")],
        [KeyboardButton(text="📚 Select Course"), KeyboardButton(text="⚙️ Manage Courses")],
        [KeyboardButton(text="🎛 Recording Controls")],
    ],
    resize_keyboard=True,
)

# ----- Recording Control Keyboard -----
recording_control_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="Stop Recording"), KeyboardButton(text="Start Recording")],
        [KeyboardButton(text="Skip Recording"), KeyboardButton(text="Default Config")],
        [KeyboardButton(text="🔙 Back")],
    ],
    resize_keyboard=True,
)

MAJORS = {0: "Computer Science", 1: "Mathematics", 2: "Statistics", 3: "Actuarial Science"}


def major_selection_kb():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=name, callback_data=f"major:{key}")]
            for key, name in MAJORS.items()
        ]
    )


def account_list_kb(users):
    """users: list of RecUser objects"""
    buttons = []
    for u in users:
        callback = f"select_account:{u.id}"
        buttons.append([InlineKeyboardButton(text=u.full_name, callback_data=callback)])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def course_list_kb(courses):
    """courses: list of dicts with keys 'code' and 'name'"""
    buttons = []
    for c in courses:
        label = f"{c['name']} ({c['code']})"
        callback = f"course_select:{c['code']}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=callback)])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def manage_course_actions_kb(rec_user_id: int, course_code: str):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📑 Episodes", callback_data=f"list_parts:{rec_user_id}:{course_code}"
                )
            ],
            [
                InlineKeyboardButton(
                    text="⚙️ Config", callback_data=f"config_course:{rec_user_id}:{course_code}"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🗑 Remove Assignment",
                    callback_data=f"delete_course:{rec_user_id}:{course_code}",
                )
            ],
        ]
    )


def manage_courses_list_kb(assignments):
    """
    assignments: list of tuples (rec_user_id, course_code, label)
    """
    buttons = []
    for rid, code, label in assignments:
        callback = f"manage_course:{rid}:{code}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=callback)])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
