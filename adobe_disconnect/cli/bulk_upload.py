"""Publish a folder, a list of dated links or links for existing episodes."""

import asyncio
import re
from itertools import groupby
from pathlib import Path
from tempfile import mkdtemp

import requests

from adobe_disconnect.config import config
from adobe_disconnect.dates import parse_persian_date, persian_date_to_text

from .common import namasha_client
from .course_upload import upload_course


def extract_date_from_filename(filename):
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:-part(\d+))?", Path(filename).stem)
    if not match:
        raise ValueError(f"Invalid dated filename: {filename}")
    return parse_persian_date(match[1]), int(match[2] or 1)


def folder_entries(folder):
    for path in sorted(folder.glob("*.mp4")):
        try:
            yield path, *extract_date_from_filename(path)
        except ValueError as exc:
            print(exc)


def download_entries(folder, parse_key):
    print(
        "Enter a date or episode ID, then its download URL on the next line. Blank line ends input."
    )
    pairs = []
    while raw := input().strip():
        url = input().strip()
        if not url:
            break
        try:
            pairs.append((parse_key(raw), url))
        except (ValueError, KeyError):
            print("Invalid date or episode ID.")
    for i, (key, url) in enumerate(pairs):
        target = folder / f"{i}.mp4"
        try:
            with (
                requests.get(url, stream=True, timeout=(15, 600)) as response,
                target.open("wb") as file,
            ):
                response.raise_for_status()
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    file.write(chunk)
            if target.stat().st_size:
                yield target, key, 1
        except (requests.RequestException, OSError) as exc:
            print(f"Download failed ({type(exc).__name__})")
            target.unlink(missing_ok=True)


def numbered_entries(entries, first, title):
    ordered = sorted(entries, key=lambda item: (item[1], item[2]))
    for number, (date, items) in enumerate(groupby(ordered, key=lambda item: item[1]), first):
        parts = list(items)
        for index, (path, _, _) in enumerate(parts, 1):
            suffix = f"-{index}" if len(parts) > 1 else ""
            yield path, f"{title} - Episode {number}{suffix}", persian_date_to_text(date)


def upload_dated(client, folder):
    title = input("Course title: ").strip()
    tags = [
        tag.strip()
        for tag in input("At least three comma-separated tags: ").split(",")
        if tag.strip()
    ]
    if len(tags) < 3:
        raise ValueError("At least three tags are required")
    start = int(input("First episode number [1]: ").strip() or 1)
    if folder:
        entries = download_entries(folder, parse_persian_date)
    else:
        entries = folder_entries(Path(input("Folder: ").strip()))
    playlist = None
    for path, name, description in numbered_entries(entries, start, title):
        if playlist is None:
            try:
                playlist = [int(client.create_playlist(title))]
            except Exception:
                print("Playlist unavailable, continuing without one.")
                playlist = []
        try:
            _, url = client.upload_video(
                path, name, description, ",".join(tags), playlist_ids=playlist
            )
            print(name, url)
        except Exception as exc:
            print(f"{name} failed ({type(exc).__name__})")


def main():
    mode = input("1. Folder  2. Dated links  3. Database course\nChoose: ").strip()
    if mode not in {"1", "2", "3"}:
        raise SystemExit("Invalid mode")
    with namasha_client() as client:
        if mode == "1":
            upload_dated(client, None)
            return
        Path(config.FILES_PATH).mkdir(parents=True, exist_ok=True)
        folder = Path(mkdtemp(prefix="bulk-", dir=config.FILES_PATH))
        print(f"Temporary downloads: {folder}")
        if mode == "2":
            upload_dated(client, folder)
        else:
            asyncio.run(upload_course(client, lambda parse: download_entries(folder, parse)))
        if input("Delete temporary downloads? [Y/n] ").lower() != "n":
            for path in folder.glob("*.mp4"):
                path.unlink()
            folder.rmdir()


if __name__ == "__main__":
    main()
