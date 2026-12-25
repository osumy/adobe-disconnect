import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


class Config:
    LMS_ENCRYPTION_KEY = os.getenv("LMS_ENCRYPTION_KEY")
    LMS_KEY_FILE = Path.home() / ".config" / "adobe-disconnect" / "lms.key"
    FILES_PATH = os.getenv("FILES_PATH") or "recordings"
    NAMASHA_USERNAME = os.getenv("NAMASHA_USERNAME")
    NAMASHA_PASSWORD = os.getenv("NAMASHA_PASSWORD")


config = Config()
