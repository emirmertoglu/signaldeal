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
    assert "add" in en_cmds and "mute" in en_cmds and "history" in en_cmds and "target" in en_cmds
    assert "ekle" in tr_cmds and "sustur" in tr_cmds and "gecmis" in tr_cmds and "hedef" in tr_cmds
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


@pytest.mark.asyncio
async def test_evaluate_deal_normalizes_currency_and_sanitizes_prices():
    def _mock_resp(payload: str) -> SimpleNamespace:
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=payload))]
        )

    # 1) Normalizes alias currency and parses string price cleanly
    with patch(
        "src.ai_matcher.acompletion",
        new=AsyncMock(
            return_value=_mock_resp(
                '{"match": true, "wish_id": 1, "price": "35.000", "currency": "₺", "reason": "Checkout price"}'
            )
        ),
    ) as mock_call:
        res = await evaluate_deal("PS5 Pro sepette 35.000 TL", [(1, "PS5 Pro")], lang="tr")
        system_msg = mock_call.await_args.kwargs["messages"][0]["content"]
        assert "Respect price limits" not in system_msg
        assert "installment" in system_msg.lower()
        assert "strikethrough" in system_msg.lower() or "old" in system_msg.lower()
    assert res.matched is True
    assert res.price == 35000.0
    assert res.currency == "TL"

    # 2) Normalizes $ and € aliases
    with patch(
        "src.ai_matcher.acompletion",
        new=AsyncMock(
            return_value=_mock_resp(
                '{"match": true, "wish_id": 2, "price": 599.5, "currency": "$", "reason": "Monitor deal"}'
            )
        ),
    ):
        res_usd = await evaluate_deal("OLED Monitor $599.50", [(2, "OLED Monitor")], lang="en")
    assert res_usd.price == 599.5
    assert res_usd.currency == "USD"

    # 3) Sanitizes zero, negative, boolean, and invalid prices to None without dropping match
    for bad_price in ("0", "-150", "true", '"N/A"'):
        with patch(
            "src.ai_matcher.acompletion",
            new=AsyncMock(
                return_value=_mock_resp(
                    f'{{"match": true, "wish_id": 1, "price": {bad_price}, "currency": "TRY", "reason": "Matched"}}'
                )
            ),
        ):
            res_bad = await evaluate_deal("PS5 Pro deal", [(1, "PS5 Pro")], lang="en")
        assert res_bad.matched is True
        assert res_bad.price is None
        assert res_bad.currency == "TL"

    # 4) Parses currency-decorated price strings from LLMs, rejects installment/contradictory strings
    with patch(
        "src.ai_matcher.acompletion",
        new=AsyncMock(
            return_value=_mock_resp(
                '{"match": true, "wish_id": 1, "price": "45.000 TL", "currency": "TL", "reason": "With suffix"}'
            )
        ),
    ):
        res_decorated = await evaluate_deal("PS5 Pro 45.000 TL", [(1, "PS5 Pro")], lang="tr")
    assert res_decorated.price == 45000.0

    with patch(
        "src.ai_matcher.acompletion",
        new=AsyncMock(
            return_value=_mock_resp(
                '{"match": true, "wish_id": 2, "price": "$599.50", "currency": "USD", "reason": "With prefix"}'
            )
        ),
    ):
        res_prefix = await evaluate_deal("Monitor $599.50", [(2, "Monitor")], lang="en")
    assert res_prefix.price == 599.5

    for ambiguous in ('"6x 6.500 TL"', '"$600 TL"'):
        with patch(
            "src.ai_matcher.acompletion",
            new=AsyncMock(
                return_value=_mock_resp(
                    f'{{"match": true, "wish_id": 1, "price": {ambiguous}, "currency": "TL", "reason": "Ambiguous"}}'
                )
            ),
        ):
            res_amb = await evaluate_deal("PS5 Pro", [(1, "PS5 Pro")], lang="tr")
        assert res_amb.matched is True
        assert res_amb.price is None
