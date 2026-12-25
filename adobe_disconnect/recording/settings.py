import json
import logging
import re
from pathlib import Path

DEFAULT_CONFIG_PATH = Path("default_recording_config.json")
DEFAULTS = {"resolution": "1280x720", "framerate": 5, "crf": 30, "audio_bitrate": "128k"}


def validate(settings: dict) -> dict:
    if not isinstance(settings, dict) or settings.keys() - DEFAULTS.keys():
        raise ValueError("Only resolution, framerate, crf and audio_bitrate are supported")
    for key, low, high in (("framerate", 1, 60), ("crf", 0, 51)):
        value = settings.get(key, DEFAULTS[key])
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"{key} must be an integer between {low} and {high}")
    size = settings.get("resolution", DEFAULTS["resolution"])
    if (
        not isinstance(size, str)
        or not re.fullmatch(r"[0-9]{2,4}x[0-9]{2,4}", size)
        or not all(64 <= int(n) <= 4096 and int(n) % 2 == 0 for n in size.split("x"))
    ):
        raise ValueError("Use even dimensions between 64 and 4096, e.g. 1280x720")
    bitrate = settings.get("audio_bitrate", DEFAULTS["audio_bitrate"])
    if (
        not isinstance(bitrate, str)
        or not re.fullmatch(r"[0-9]{2,3}k", bitrate)
        or not 16 <= int(bitrate[:-1]) <= 512
    ):
        raise ValueError("Audio bitrate must be between 16k and 512k")
    return settings


def _overrides(text: str) -> dict:
    try:
        return validate(json.loads(text))
    except ValueError:
        logging.getLogger(__name__).warning("Ignoring invalid saved recording settings")
        return {}


def load_default_config() -> dict:
    try:
        return DEFAULTS | _overrides(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return DEFAULTS.copy()


def get_effective_config(assignment) -> dict:
    return load_default_config() | _overrides(assignment.recording_config or "{}")


def update_defaults(settings: dict) -> None:
    merged = load_default_config() | validate(settings)
    temp = DEFAULT_CONFIG_PATH.with_suffix(".json.tmp")
    temp.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    temp.replace(DEFAULT_CONFIG_PATH)
