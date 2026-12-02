from src.config import Settings


def _make_settings(**overrides) -> Settings:
    defaults = {
        "bot_token": "test-token",
        "tg_api_id": 12345,
        "tg_api_hash": "test-hash",
        "allowed_user_id": 1001,
    }
    defaults.update(overrides)
    return Settings(_env_file=None, **defaults)


def test_notify_user_ids_default_only_owner():
    s = _make_settings()
    assert s.extra_notify_ids == []
    assert s.notify_user_ids == [1001]


def test_notify_user_ids_comma_separated_and_deduplicated():
    s = _make_settings(extra_notify_ids="2002, 1001, 3003, 2002")
    assert s.extra_notify_ids == [2002, 1001, 3003, 2002]
    assert s.notify_user_ids == [1001, 2002, 3003]


def test_notify_user_ids_empty_string():
    s = _make_settings(extra_notify_ids="")
    assert s.extra_notify_ids == []
    assert s.notify_user_ids == [1001]


def test_notify_user_ids_from_env(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "test-token")
    monkeypatch.setenv("TG_API_ID", "12345")
    monkeypatch.setenv("TG_API_HASH", "test-hash")
    monkeypatch.setenv("ALLOWED_USER_ID", "1001")
    monkeypatch.setenv("EXTRA_NOTIFY_IDS", "2002, 3003, 1001")

    s = Settings(_env_file=None)
    assert s.notify_user_ids == [1001, 2002, 3003]


def test_notify_user_ids_empty_from_env(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "test-token")
    monkeypatch.setenv("TG_API_ID", "12345")
    monkeypatch.setenv("TG_API_HASH", "test-hash")
    monkeypatch.setenv("ALLOWED_USER_ID", "1001")
    monkeypatch.setenv("EXTRA_NOTIFY_IDS", "")

    s = Settings(_env_file=None)
    assert s.notify_user_ids == [1001]
