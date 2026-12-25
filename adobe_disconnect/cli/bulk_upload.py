import os
import sys
import re
import requests
import time
import asyncio
from datetime import datetime
from collections import defaultdict

from persiantools.jdatetime import JalaliDate
from adobe_disconnect.platforms.namasha import Namasha
from sqlalchemy import select, update

# ---------- Database helpers (shared with bot) ----------
from adobe_disconnect.storage.database import async_session
from adobe_disconnect.storage.models import RecUserCourse, RecordedEpisode, Course, RecUser
from adobe_disconnect.config import config

# ---------- Persian date helpers (unchanged) ----------
def parse_persian_date(date_str):
    date_str = date_str.strip().replace('\u06F0','0').replace('\u06F1','1').replace('\u06F2','2') \
                                  .replace('\u06F3','3').replace('\u06F4','4').replace('\u06F5','5') \
                                  .replace('\u06F6','6').replace('\u06F7','7').replace('\u06F8','8').replace('\u06F9','9')
    if '-' in date_str:
        parts = date_str.split('-')
        if len(parts) == 3:
            return JalaliDate(int(parts[0]), int(parts[1]), int(parts[2]))
    if '/' in date_str:
        parts = date_str.split('/')
        if len(parts) == 3:
            day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
            if year < 100:
                year += 1400
            return JalaliDate(year, month, day)
    raise ValueError(f"Cannot parse date: {date_str}")

def persian_date_to_text(jdate):
    months = {1:"فروردین", 2:"اردیبهشت", 3:"خرداد", 4:"تیر", 5:"مرداد", 6:"شهریور",
              7:"مهر", 8:"آبان", 9:"آذر", 10:"دی", 11:"بهمن", 12:"اسفند"}
    return f"{jdate.day} {months[jdate.month]} {jdate.year}"

# ---------- Folder mode helpers (unchanged) ----------
def extract_date_from_filename(filename):
    base = os.path.splitext(filename)[0]
    m = re.match(r'^(\d{4}-\d{2}-\d{2})(?:-part(\d+))?$', base)
    if not m:
        raise ValueError(f"Cannot parse filename: {filename}")
    date_str = m.group(1)
    part = int(m.group(2)) if m.group(2) else 1
    return parse_persian_date(date_str), part

def collect_folder_files(folder_path):
    files = []
    for f in sorted(os.listdir(folder_path)):
        if f.endswith('.mp4'):
            full = os.path.join(folder_path, f)
            mtime = os.path.getmtime(full)
            try:
                date, part = extract_date_from_filename(f)
            except ValueError:
                print(f"Skipping unparseable filename: {f}")
                continue
            files.append((full, f, mtime, date, part))
    files.sort(key=lambda x: x[2])
    return files

# ---------- Direct link helpers (unchanged) ----------
def collect_links_entries():
    print("Enter entries line by line. Each entry consists of two lines:")
    print("  Line 1: date (e.g., 1405-01-16 or 17/01/1405)")
    print("  Line 2: download URL")
    print("End with an empty line (press Enter twice).")
    entries = []
    while True:
        date_line = input().strip()
        if not date_line:
            break
        url_line = input().strip()
        if not url_line:
            break
        entries.append((date_line, url_line))
    return entries

def download_file(url, save_path):
    try:
        resp = requests.get(url, stream=True, timeout=600)
        resp.raise_for_status()
        with open(save_path, 'wb') as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
        return True
    except Exception as e:
        print(f"Failed to download {url}: {e}")
        return False

# ---------- Upload logic for folder & direct modes (unchanged) ----------
def upload_episodes(episodes, start_number, course_title, tags, client):
    episodes.sort(key=lambda x: x[1])
    by_date = defaultdict(list)
    for path, d, part in episodes:
        by_date[d].append((path, part))
    sorted_dates = sorted(by_date.keys())
    playlist_id = None
    day_counter = 0
    for date_key in sorted_dates:
        group = by_date[date_key]
        group.sort(key=lambda x: x[1])
        total = len(group)
        main_num = start_number + day_counter
        for idx, (path, part) in enumerate(group, 1):
            title = f"{course_title} - قسمت {main_num}-{idx}" if total > 1 else f"{course_title} - قسمت {main_num}"
            desc = persian_date_to_text(date_key)
            pl_ids = []
            if playlist_id is None:
                try:
                    new_id = client.create_playlist(course_title)
                    playlist_id = int(new_id)
                    pl_ids = [playlist_id]
                    print(f"  Created playlist '{course_title}' (ID {playlist_id})")
                except Exception as e:
                    print(f"  Failed to create playlist: {e}")
                    pl_ids = []
            else:
                pl_ids = [playlist_id]
            print(f"Uploading {os.path.basename(path)} as '{title}'...")
            try:
                video_id, video_url = client.upload_video(
                    file_path=path, title=title, description=desc,
                    tags=tags, category_id=9, playlist_ids=pl_ids
                )
                print(f"  Success: id={video_id}, url={video_url}")
            except Exception as e:
                print(f"  Upload failed: {e}")
        day_counter += 1

# ---------- Database‑driven mode ----------
async def process_database_course(client):
    """Mode 3: upload episodes of a course already in the database."""
    async with async_session() as session:
        # 1. List all assignments (course + user)
        result = await session.execute(
            select(RecUserCourse, RecUser.full_name, Course.name)
            .join(RecUser, RecUserCourse.rec_user_id == RecUser.id)
            .join(Course, RecUserCourse.course_code == Course.code)
        )
        rows = result.all()
        if not rows:
            print("No courses found.")
            return
        print("Available assignments:")
        for i, (rc, uname, cname) in enumerate(rows, 1):
            print(f"{i}. {cname} (user: {uname})")
        choice = input("Select assignment number: ").strip()
        try:
            idx = int(choice) - 1
            rec_user_course, user_name, course_name = rows[idx]
        except (ValueError, IndexError):
            print("Invalid selection.")
            return

        # 2. Fetch all episodes for this assignment, show ID, title, status
        ep_result = await session.execute(
            select(RecordedEpisode)
            .where(
                RecordedEpisode.course_code == rec_user_course.course_code,
                RecordedEpisode.rec_user_id == rec_user_course.rec_user_id
            )
            .order_by(RecordedEpisode.episode_number.asc())
        )
        episodes = ep_result.scalars().all()
        if not episodes:
            print("No episodes found.")
            return
        print("\nEpisodes:")
        for ep in episodes:
            print(f"  ID {ep.id:>4} | {ep.episode_number:>3}. {ep.title} [{ep.status}]")
        print()

    # 3. Playlist
    pl_choice = input("Playlist: (e)xisting ID, (c)reate new, (s)kip: ").strip().lower()
    playlist_id = None
    if pl_choice == 'e':
        pid_str = input("Enter playlist ID: ").strip()
        try:
            playlist_id = int(pid_str)
        except ValueError:
            print("Invalid ID – skipping playlist.")
    elif pl_choice == 'c':
        pl_name = rec_user_course.title_prefix or course_name
        try:
            new_id = client.create_playlist(pl_name)
            playlist_id = int(new_id)
            print(f"Created playlist '{pl_name}' (ID {playlist_id})")
            async with async_session() as sess:
                rcu = await sess.get(RecUserCourse, (rec_user_course.rec_user_id, rec_user_course.course_code))
                if rcu:
                    rcu.playlist_id = playlist_id
                    await sess.commit()
        except Exception as e:
            print(f"Failed to create playlist: {e}")

    # 4. Collect **episode ID** and download URL pairs
    print("\nEnter entries: <episode ID> on first line, <download URL> on second line.")
    print("(You can find the ID in the list above – use the number in the 'ID' column)")
    print("End with an empty line.")
    download_list = []
    while True:
        ep_line = input().strip()
        if not ep_line:
            break
        url_line = input().strip()
        if not url_line:
            break
        try:
            ep_id = int(ep_line)
            async with async_session() as sess:
                ep_obj = await sess.get(RecordedEpisode, ep_id)
            if not ep_obj or ep_obj.course_code != rec_user_course.course_code or ep_obj.rec_user_id != rec_user_course.rec_user_id:
                print(f"  Episode ID {ep_id} not found in this assignment – skipping.")
                continue
            download_list.append((ep_obj, url_line))
        except ValueError:
            print("Invalid episode ID – skipping.")

    if not download_list:
        print("No entries to process.")
        return

    # 5. Download and upload each
    temp_dir = os.path.join(config.FILES_PATH, "bulk_temp")
    os.makedirs(temp_dir, exist_ok=True)
    temp_files = []
    for ep_obj, url in download_list:
        fname = f"ep_{ep_obj.id}.mp4"
        path = os.path.join(temp_dir, fname)
        print(f"Downloading {url} ...")
        if not download_file(url, path):
            continue
        temp_files.append(path)

        title = ep_obj.title
        desc = ep_obj.persian_date_str or ""
        tags = rec_user_course.tags or "ویدیوی ضبط شده,شهید بهشتی,دانشکده ریاضی"
        pl_ids = [playlist_id] if playlist_id else []

        print(f"Uploading '{title}' ...")
        try:
            video_id, video_url = client.upload_video(
                file_path=path, title=title, description=desc,
                tags=tags, category_id=9, playlist_ids=pl_ids
            )
            print(f"  Success: id={video_id}, url={video_url}")
            async with async_session() as sess:
                await sess.execute(
                    update(RecordedEpisode)
                    .where(RecordedEpisode.id == ep_obj.id)
                    .values(status="uploaded", uploaded_at=datetime.utcnow(), last_error=None)
                )
                await sess.commit()
        except Exception as e:
            error_msg = str(e)[:500]
            print(f"  Failed: {error_msg}")
            async with async_session() as sess:
                await sess.execute(
                    update(RecordedEpisode)
                    .where(RecordedEpisode.id == ep_obj.id)
                    .values(last_error=error_msg)
                )
                await sess.commit()

    # Cleanup
    keep = input("Delete downloaded temp files? (y/n, default y): ").strip().lower()
    if keep != 'n':
        for p in temp_files:
            try: os.remove(p)
            except OSError: pass
        try: os.rmdir(temp_dir)
        except OSError: pass
        print("Temporary files deleted.")
    else:
        print(f"Files kept in {temp_dir}")

# ========== Main (updated with Mode 3) ==========
def main():
    # Login
    client = Namasha()
    try:
        client.login()
        print("Session loaded successfully.\n")
    except Exception:
        username = os.getenv("NAMASHA_USERNAME") or input("Username: ").strip()
        password = os.getenv("NAMASHA_PASSWORD") or input("Password: ").strip()
        client = Namasha(username, password)
        client.login()
        print("Login successful.\n")

    # Mode selection
    print("Select source type:")
    print("1 - Local folder (files named like 1405-01-16.mp4)")
    print("2 - Direct download links (manual date entry)")
    print("3 - Database course (use existing scanner data)")
    mode = input("Enter 1, 2 or 3: ").strip()
    if mode not in ('1', '2', '3'):
        print("Invalid choice.")
        sys.exit(1)

    if mode == '3':
        asyncio.run(process_database_course(client))
        return

    # ----- Modes 1 & 2 (unchanged) -----
    course_title = input("Enter course title: ").strip()
    tags_input = input("Enter tags (comma separated, min 3): ").strip()
    tags = tags_input
    if len(tags.split(',')) < 3:
        print("Error: at least 3 tags required.")
        sys.exit(1)
    start_num = input("Enter starting episode number (default 1): ").strip()
    start_num = int(start_num) if start_num else 1

    episodes = []
    if mode == '1':
        folder = input("Enter folder path: ").strip()
        if not os.path.isdir(folder):
            print(f"Folder '{folder}' does not exist.")
            sys.exit(1)
        files = collect_folder_files(folder)
        for full, fname, mtime, date, part in files:
            episodes.append((full, date, part))
    else:  # mode == '2'
        entries = collect_links_entries()
        if not entries:
            print("No entries provided.")
            sys.exit(1)
        download_dir = os.path.join(os.getcwd(), "bulk_downloads")
        os.makedirs(download_dir, exist_ok=True)
        temp_files = []
        for date_str, url in entries:
            try:
                date = parse_persian_date(date_str)
            except ValueError as e:
                print(f"Skipping invalid date '{date_str}': {e}")
                continue
            idx = len(temp_files) + 1
            fname = f"temp_dl_{idx}.mp4"
            path = os.path.join(download_dir, fname)
            print(f"Downloading {url} ...")
            if download_file(url, path):
                episodes.append((path, date, 1))
                temp_files.append(path)
            else:
                print(f"Download failed, skipping.")
        if not episodes:
            print("No files to upload.")
            sys.exit(0)
        episodes.sort(key=lambda x: x[1])
        date_parts = defaultdict(int)
        new_episodes = []
        for path, d, _ in episodes:
            date_parts[d] += 1
            new_episodes.append((path, d, date_parts[d]))
        episodes = new_episodes

    print("\nStarting uploads...")
    upload_episodes(episodes, start_num, course_title, tags, client)

    if mode == '2':
        keep = input("Delete downloaded temp files? (y/n, default y): ").strip().lower()
        if keep != 'n':
            for p in temp_files:
                try: os.remove(p)
                except OSError: pass
            try: os.rmdir(download_dir)
            except OSError: pass
            print("Temporary files deleted.")

    print("All done.")

if __name__ == "__main__":
    main()
