from datetime import UTC, datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import declarative_base

Base = declarative_base()


def utc_now() -> datetime:
    """Retain naive UTC timestamps for existing SQLite databases."""
    return datetime.now(UTC).replace(tzinfo=None)


class RecUser(Base):
    __tablename__ = "rec_users"

    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True, nullable=False)
    password = Column(String, nullable=False)
    full_name = Column(String)
    major_id = Column(Integer, default=0)


class Course(Base):
    __tablename__ = "courses"

    code = Column(String(50), primary_key=True)
    name = Column(String(500), nullable=False)
    domain = Column(String(100), nullable=False)
    course_page_id = Column(Integer, nullable=False)
    online_class_id = Column(Integer, nullable=True)  # می‌تواند None باشد


class RecUserCourse(Base):
    __tablename__ = "rec_user_courses"

    rec_user_id = Column(Integer, ForeignKey("rec_users.id"), primary_key=True)
    course_code = Column(String(50), ForeignKey("courses.code"), primary_key=True)
    created_at = Column(DateTime, default=utc_now)
    recording_config = Column(Text)  # json string for future per-course settings
    title_prefix = Column(String(200))
    tags = Column(String(500))
    playlist_id = Column(Integer, nullable=True)


class RecordedEpisode(Base):
    __tablename__ = "recorded_episodes"

    id = Column(Integer, primary_key=True)
    course_code = Column(String, nullable=False, index=True)
    rec_user_id = Column(Integer, nullable=False, index=True)
    episode_number = Column(Integer, nullable=False)
    title = Column(String(500))
    recording_date = Column(DateTime, nullable=True)
    source_url = Column(String, unique=True, nullable=False)
    status = Column(
        String, default="pending", index=True
    )  # pending / recording / recorded / uploading / uploaded / failed
    file_path = Column(String)
    discovered_at = Column(DateTime, default=utc_now)
    recorded_at = Column(DateTime, nullable=True)
    retry_count_record = Column(Integer, default=0)
    retry_count_upload = Column(Integer, default=0)
    last_error = Column(Text)
    persian_date_str = Column(String(200), nullable=True)
    uploaded_at = Column(DateTime, nullable=True)
