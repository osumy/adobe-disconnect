from types import SimpleNamespace

import pytest

from adobe_disconnect.recording import settings


@pytest.mark.parametrize(
    "data",
    [
        [],
        None,
        {"foo": 1},
        {"crf": True},
        {"framerate": -1},
        {"resolution": "107x108"},
        {"audio_bitrate": "1M"},
    ],
)
def test_bad_override(data):
    with pytest.raises(ValueError):
        settings.validate(data)


def test_merge_and_reset(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(settings, "DEFAULT_CONFIG_PATH", path)
    settings.update_defaults({"framerate": 10})
    assignment = SimpleNamespace(recording_config='{"crf":21}')
    assert settings.get_effective_config(assignment) == settings.DEFAULTS | {
        "framerate": 10,
        "crf": 21,
    }
    assignment.recording_config = None
    assert settings.get_effective_config(assignment)["crf"] == 30
    path.write_text("invalid")
    assert settings.load_default_config() == settings.DEFAULTS
