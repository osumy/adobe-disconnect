import pytest

from adobe_disconnect.recording.browser import parse_duration
from adobe_disconnect.recording.capture import capture_command


def test_player_clock():
    assert parse_duration("00:01 / 01:10:15") == 4215
    assert parse_duration("00:00 / 41:01") == 2461
    with pytest.raises(ValueError):
        parse_duration("not ready")


def test_private_devices():
    args = capture_command(
        {"DISPLAY": ":33", "PULSE_SINK": "private"}, "test.mp4", 30, "1280x720", 5, 30, "128k"
    )
    assert ":33.0" in args and "private.monitor" in args
    assert args[args.index("-t") + 1] == "30"
