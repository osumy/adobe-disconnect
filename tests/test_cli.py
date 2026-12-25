from adobe_disconnect.cli.bulk_upload import folder_entries, numbered_entries
from adobe_disconnect.cli.channel_stats import convert_persian_digits


def test_bulk_sort(tmp_path):
    for name in ("1405-01-01-part10", "1405-01-01-part2", "1405-01-02", "invalid"):
        (tmp_path / f"{name}.mp4").touch()
    entries = list(numbered_entries(folder_entries(tmp_path), 3, "Course"))
    assert [row[1] for row in entries] == [
        "Course - Episode 3-1",
        "Course - Episode 3-2",
        "Course - Episode 4",
    ]
    assert entries[0][0].stem.endswith("part2")
    assert entries[-1][2] == "2 فروردین 1405"


def test_playlist_numbers():
    assert convert_persian_digits("۱٬۲۳۴") == 1234
