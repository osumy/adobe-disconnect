import asyncio
import os
import shutil
from collections import defaultdict

from persiantools.jdatetime import JalaliDate

from .common import choose_assignment


async def main():
    print("=== Copy episodes by course ===")

    selection = await choose_assignment()
    if not selection:
        return
    _, _, episodes = selection

    # 2. Destination folder
    dest_folder = input("Enter destination folder path: ").strip()
    if not os.path.exists(dest_folder):
        try:
            os.makedirs(dest_folder, exist_ok=True)
            print(f"Created folder: {dest_folder}")
        except OSError as e:
            print(f"Cannot create folder: {e}")
            return

    # 4. Group by Persian (Jalali) date, skip episodes without a date
    date_groups = defaultdict(list)
    skipped_no_date = 0
    for ep in episodes:
        if ep.recording_date is None:
            skipped_no_date += 1
            continue

        # Convert Gregorian datetime to Jalali date
        try:
            jdate = JalaliDate(ep.recording_date.date())  # Jalali date (year, month, day)
        except Exception as e:
            print(f"Conversion error for episode {ep.id}: {e} – skipping")
            continue

        date_groups[jdate].append(ep)

    if skipped_no_date:
        print(f"Skipped {skipped_no_date} episodes with missing recording date.")

    # 5. Copy with proper names
    copied = 0
    for jdate, group in date_groups.items():
        group.sort(key=lambda ep: ep.recording_date)
        total = len(group)
        # Build Persian date string, e.g., "1405-01-23"
        date_str = jdate.isoformat()

        for idx, ep in enumerate(group, start=1):
            if total > 1:
                new_name = f"{date_str}-part{idx}.mp4"
            else:
                new_name = f"{date_str}.mp4"

            if not ep.file_path or not os.path.exists(ep.file_path):
                print(f"SKIP episode {ep.id}: source file missing ({ep.file_path})")
                continue

            dest_path = os.path.join(dest_folder, new_name)
            try:
                shutil.copy2(ep.file_path, dest_path)
                print(f"Copied: {ep.file_path} -> {dest_path}")
                copied += 1
            except OSError as e:
                print(f"ERROR copying episode {ep.id}: {e}")

    total_valid = sum(len(g) for g in date_groups.values())
    print(f"\nDone. {copied}/{total_valid} episodes copied.")


if __name__ == "__main__":
    asyncio.run(main())
