"""Route menu commands before state-specific text input."""

from aiogram import Router

from . import accounts, controls, courses, enrollment, episodes, menu, preferences

router = Router()
router.include_routers(
    menu.router,
    accounts.router,
    enrollment.router,
    courses.router,
    episodes.router,
    controls.router,
    preferences.router,
)
