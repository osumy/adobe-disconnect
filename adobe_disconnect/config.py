import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    BOT_TOKEN = os.getenv("BOT_TOKEN")
    API_BASE_URL = os.getenv("API_BASE_URL")
    FILES_PATH = os.getenv("FILES_PATH") or "recordings"
    NAMASHA_USERNAME = os.getenv("NAMASHA_USERNAME")
    NAMASHA_PASSWORD = os.getenv("NAMASHA_PASSWORD")

    @staticmethod
    def allowed_users() -> frozenset[int]:
        ids = frozenset(int(v) for v in os.getenv("ALLOWED_USER_IDS", "").split(",") if v.strip())
        if not ids or min(ids) <= 0:
            raise ValueError("Set ALLOWED_USER_IDS to the Telegram IDs of trusted operators")
        return ids


config = Config()
