from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
import pytest
from src.ai_matcher import evaluate_deal, extract_json_object
from src.bot import parse_duration
from src.i18n import TRANSLATIONS, get_bot_commands, t
from src.listener import DealDeduplicator


def test_translation_keys_parity():
    en_keys = set(TRANSLATIONS["en"].keys())
    tr_keys = set(TRANSLATIONS["tr"].keys())
    assert en_keys == tr_keys


def test_bot_commands_localized():
    en_cmds = [c.command for c in get_bot_commands("en")]
    tr_cmds = [c.command for c in get_bot_commands("tr")]
    assert "add" in en_cmds and "mute" in en_cmds and "history" in en_cmds
    assert "ekle" in tr_cmds and "sustur" in tr_cmds and "gecmis" in tr_cmds
    assert "SignalDeal" in t("welcome", lang="en")
    assert "Gürültüyü sustur" in t("welcome", lang="tr")


def test_parse_duration():
    assert parse_duration("30m") == timedelta(minutes=30)
    assert parse_duration("30dk") == timedelta(minutes=30)
    assert parse_duration("2h") == timedelta(hours=2)
    assert parse_duration("2s") == timedelta(hours=2)
    assert parse_duration("1d") == timedelta(days=1)
    assert parse_duration("1g") == timedelta(days=1)
    assert parse_duration("0h") is None
    assert parse_duration("invalid") is None


def test_deduplicator():
    dedup = DealDeduplicator(ttl_seconds=60)
    assert dedup.is_duplicate("Macbook Pro   M5 Max deal!", now=100.0) is False
    assert dedup.is_duplicate("  macbook pro m5 max deal! ", now=110.0) is True
    # After TTL expires, it is accepted again
    assert dedup.is_duplicate("macbook pro m5 max deal!", now=170.0) is False


def test_extract_json_object():
    assert extract_json_object('```json\n{"match": true, "wish_id": 1, "reason": "ok"}\n```') == {
        "match": True,
        "wish_id": 1,
        "reason": "ok",
    }
    assert extract_json_object('Sure! Here is JSON: {"match": false, "wish_id": null, "reason": ""}') == {
        "match": False,
        "wish_id": None,
        "reason": "",
    }


@pytest.mark.asyncio
async def test_evaluate_deal_mocked():
    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content='{"match": true, "wish_id": 1, "reason": "M5 Max exceeds M5 Pro+"}'
                )
            )
        ]
    )
    with patch("src.ai_matcher.acompletion", new=AsyncMock(return_value=fake_response)):
        res = await evaluate_deal(
            "Apple MacBook Pro M5 Max 36GB on sale!",
            [(1, "Macbook Pro M5 Pro+")],
            lang="en",
        )
    assert res.matched is True
    assert res.wish_id == 1
    assert "M5 Max" in res.reason
