from adobe_disconnect.telegram.app import create_dispatcher
from adobe_disconnect.telegram.handlers import router


def test_operator_router(monkeypatch):
    monkeypatch.setenv("ALLOWED_USER_IDS", "42")
    dispatcher = create_dispatcher(router)
    assert set(dispatcher.resolve_used_update_types()) == {"message", "callback_query"}
