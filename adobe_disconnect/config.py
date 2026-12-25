import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    FILES_PATH = os.getenv("FILES_PATH") or "recordings"
    NAMASHA_USERNAME = os.getenv("NAMASHA_USERNAME")
    NAMASHA_PASSWORD = os.getenv("NAMASHA_PASSWORD")


config = Config()
