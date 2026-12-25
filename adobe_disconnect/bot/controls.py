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


@router.message(F.text == "🎛 Recording Controls")
async def show_recording_control_warning(message: Message):
    await message.answer(
        "⚠️ Shared recording queue\n\n"
        "These controls affect every course and operator.\n"
        "Check with other operators before stopping or skipping a recording.\n\n"
        "Choose an action or go back.",
        reply_markup=recording_control_kb,
    )


@router.message(F.text == "Stop Recording")
async def stop_recording_handler(message: Message):
    control.stop()
    await message.answer(
        "⏸ Stop requested. Select Start Recording to resume.", reply_markup=recording_control_kb
    )


@router.message(F.text == "Skip Recording")
async def skip_recording_handler(message: Message):
    if control.current is None:
        await message.answer("No recording is in progress.", reply_markup=recording_control_kb)
        return
    control.skip()
    await message.answer(
        "Stopping this recording. The episode will stay in the queue for the next cycle.",
        reply_markup=recording_control_kb,
    )


@router.message(F.text == "Start Recording")
async def start_recording_handler(message: Message):
    control.resume()
    await message.answer("▶️ Recording queue resumed.", reply_markup=recording_menu)
