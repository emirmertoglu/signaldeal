from types import SimpleNamespace
import asyncio
from unittest.mock import AsyncMock, patch
import pytest
from src.ai_matcher import MatchResult
from src.bot import cmd_add, cmd_edit, cmd_list, cmd_target, cmd_test
from src.db import Database, Wish
from src.listener import handle_deal_message
from src.target_price import (
    ParsedTargetArg,
    ParsedWishInput,
    TargetDecisionStatus,
    evaluate_target_price,
    format_price,
    normalize_currency,
    parse_price_amount,
    parse_target_arg,
    parse_wish_input,
)


def test_normalize_currency_aliases_and_fallback() -> None:
    assert normalize_currency("tl") == "TL"
    assert normalize_currency("TRY") == "TL"
    assert normalize_currency("₺") == "TL"
    assert normalize_currency("$") == "USD"
    assert normalize_currency("usd") == "USD"
    assert normalize_currency("€") == "EUR"
    assert normalize_currency("eur") == "EUR"
    assert normalize_currency(None, default="$") == "USD"
    assert normalize_currency("", default="EUR") == "EUR"


def test_parse_price_amount_turkish_and_international_formats() -> None:
    assert parse_price_amount("35000") == 35000.0
    assert parse_price_amount("35.000") == 35000.0
    assert parse_price_amount("1.250.000") == 1250000.0
    assert parse_price_amount("35,000") == 35000.0
    assert parse_price_amount("35.000,50") == 35000.5
    assert parse_price_amount("35,000.50") == 35000.5
    assert parse_price_amount("599.99") == 599.99
    assert parse_price_amount("599,90") == 599.9
    assert parse_price_amount("0.500") == 0.5
    assert parse_price_amount("0,500") == 0.5
    assert parse_price_amount("35k") == 35000.0
    assert parse_price_amount("35.5K") == 35500.0
    assert parse_price_amount("35,5k") == 35500.0
    assert parse_price_amount("0") is None
    assert parse_price_amount("-100") is None
    assert parse_price_amount("abc") is None


def test_parse_wish_input_extracts_inline_target_and_cleans_query() -> None:
    assert parse_wish_input("PS5 Pro < 35.000 TL") == ParsedWishInput(
        query="PS5 Pro", target_price=35000.0, target_currency="TL"
    )
    assert parse_wish_input("27 inch 4K OLED Monitor <= 600$") == ParsedWishInput(
        query="27 inch 4K OLED Monitor", target_price=600.0, target_currency="USD"
    )
    assert parse_wish_input("Macbook Pro M5 <= $1,899.50") == ParsedWishInput(
        query="Macbook Pro M5", target_price=1899.5, target_currency="USD"
    )
    assert parse_wish_input("RTX 5080 < 55k", default_currency="TL") == ParsedWishInput(
        query="RTX 5080", target_price=55000.0, target_currency="TL"
    )
    assert parse_wish_input("RTX 5080 < 55k !acil") == ParsedWishInput(
        query="RTX 5080 !acil", target_price=55000.0, target_currency="TL"
    )
    assert parse_wish_input("iPhone 16 Pro <= 1100€") == ParsedWishInput(
        query="iPhone 16 Pro", target_price=1100.0, target_currency="EUR"
    )


def test_parse_wish_input_without_target_or_invalid_target_preserves_query() -> None:
    assert parse_wish_input("Macbook Pro M5 Pro+") == ParsedWishInput(
        query="Macbook Pro M5 Pro+", target_price=None, target_currency=None
    )
    assert parse_wish_input("PS5 Pro < 0 TL") == ParsedWishInput(
        query="PS5 Pro < 0 TL", target_price=None, target_currency=None
    )
    assert parse_wish_input("< 35000 TL") == ParsedWishInput(
        query="< 35000 TL", target_price=None, target_currency=None
    )


def test_evaluate_target_price_core_decisions() -> None:
    # No target -> always notify
    no_target = evaluate_target_price(
        target_price=None,
        target_currency=None,
        deal_price=99000.0,
        deal_currency="TL",
    )
    assert no_target.status is TargetDecisionStatus.NO_TARGET
    assert no_target.should_notify is True

    # Strictly below target -> notify
    below = evaluate_target_price(
        target_price=35000.0,
        target_currency="TL",
        deal_price=32500.0,
        deal_currency="TRY",
    )
    assert below.status is TargetDecisionStatus.TARGET_MET
    assert below.should_notify is True
    assert below.target_currency == "TL"
    assert below.deal_currency == "TL"

    # Exact equality -> notify (<=)
    equal = evaluate_target_price(
        target_price=35000.0,
        target_currency="TL",
        deal_price=35000.0,
        deal_currency="₺",
    )
    assert equal.status is TargetDecisionStatus.TARGET_MET
    assert equal.should_notify is True

    # Above target -> suppress
    above = evaluate_target_price(
        target_price=35000.0,
        target_currency="TL",
        deal_price=35001.0,
        deal_currency="TL",
    )
    assert above.status is TargetDecisionStatus.ABOVE_TARGET
    assert above.should_notify is False


def test_format_price_localized() -> None:
    assert format_price(35000.0, "TL", lang="tr") == "35.000 TL"
    assert format_price(35000.5, "TL", lang="tr") == "35.000,50 TL"
    assert format_price(600.0, "USD", lang="en") == "600 USD"
    assert format_price(1899.5, "USD", lang="en") == "1,899.50 USD"


@pytest.mark.asyncio
async def test_bot_add_and_list_with_and_without_target_price(tmp_path, monkeypatch) -> None:
    db = Database(str(tmp_path / "bot.db"))
    await db.init()

    fake_settings = SimpleNamespace(language="tr", default_currency="TL")
    monkeypatch.setattr("src.config.settings", fake_settings)

    # 1) Add wish without target price
    msg_plain = SimpleNamespace(text="/ekle Macbook Pro M5", answer=AsyncMock())
    await cmd_add(msg_plain, db)
    assert await db.get_wish(1) == Wish(
        id=1, query="Macbook Pro M5", target_price=None, target_currency=None
    )
    plain_reply = msg_plain.answer.await_args.args[0]
    assert "Macbook Pro M5" in plain_reply
    assert "🎯" not in plain_reply

    # 2) Add wish with inline target price (default TL)
    msg_targeted = SimpleNamespace(text="/ekle PS5 Pro < 35.000", answer=AsyncMock())
    await cmd_add(msg_targeted, db)
    assert await db.get_wish(2) == Wish(
        id=2, query="PS5 Pro", target_price=35000.0, target_currency="TL"
    )
    targeted_reply = msg_targeted.answer.await_args.args[0]
    assert "PS5 Pro" in targeted_reply
    assert "35.000 TL" in targeted_reply

    # 3) Add wish with USD inline target
    msg_usd = SimpleNamespace(text="/add OLED Monitor <= 600$", answer=AsyncMock())
    await cmd_add(msg_usd, db)
    assert await db.get_wish(3) == Wish(
        id=3, query="OLED Monitor", target_price=600.0, target_currency="USD"
    )

    # 4) /liste shows target for #2 and #3, omits for #1
    msg_list = SimpleNamespace(text="/liste", answer=AsyncMock())
    await cmd_list(msg_list, db)
    list_text = msg_list.answer.await_args.args[0]
    lines = list_text.splitlines()
    line1 = next(l for l in lines if "#1" in l)
    line2 = next(l for l in lines if "#2" in l)
    line3 = next(l for l in lines if "#3" in l)
    assert "🎯" not in line1
    assert "PS5 Pro" in line2 and "35.000 TL" in line2
    assert "OLED Monitor" in line3 and "600 USD" in line3

    # 5) /add inherits custom DEFAULT_CURRENCY when omitted
    monkeypatch.setattr(
        "src.config.settings", SimpleNamespace(language="en", default_currency="USD")
    )
    msg_default_usd = SimpleNamespace(text="/add 4K Monitor < 600", answer=AsyncMock())
    await cmd_add(msg_default_usd, db)
    assert await db.get_wish(4) == Wish(
        id=4, query="4K Monitor", target_price=600.0, target_currency="USD"
    )
    assert "600 USD" in msg_default_usd.answer.await_args.args[0]


@pytest.mark.asyncio
async def test_listener_target_price_notify_suppress_and_lifecycle(tmp_path, monkeypatch) -> None:
    db = Database(str(tmp_path / "listener.db"))
    await db.init()
    await db.add_channel("@deals")
    wid_plain = await db.add_wish("Macbook Pro M5")
    wid_target = await db.add_wish("PS5 Pro", target_price=35000.0, target_currency="TL")

    fake_settings = SimpleNamespace(
        language="tr",
        default_currency="TL",
        allowed_user_id=1001,
        notify_user_ids=[1001],
    )
    monkeypatch.setattr("src.config.settings", fake_settings)

    bot = SimpleNamespace(send_message=AsyncMock())

    # 1) Wish without target price always notifies
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid_plain, reason="Good deal", price=89000.0, currency="TL"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=10,
            text="Macbook Pro M5 89.000 TL",
            entity_urls=[],
            is_muted=False,
        )
    assert bot.send_message.await_count == 1
    sent_plain = bot.send_message.await_args.kwargs["text"]
    assert "Macbook Pro M5" in sent_plain
    assert "Hedef Tuttu" not in sent_plain

    # 2) Wish with target price: deal_price > target_price is suppressed
    bot.send_message.reset_mock()
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid_target, reason="PS5 Pro sale", price=39000.0, currency="TL"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=11,
            text="PS5 Pro 39.000 TL",
            entity_urls=[],
            is_muted=False,
        )
    assert bot.send_message.await_count == 0
    assert len(await db.list_recent_matches()) == 1  # only the first plain match

    # 3) Wish with target price: deal_price == target_price notifies with badge, stays active, no urgent prefix
    bot.send_message.reset_mock()
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid_target, reason="PS5 Pro dropped", price=35000.0, currency="TL"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=12,
            text="PS5 Pro 35.000 TL",
            entity_urls=[],
            is_muted=False,
        )
    assert bot.send_message.await_count == 1
    sent_hit = bot.send_message.await_args.kwargs["text"]
    assert "🎯 Hedef Tuttu: 35.000 TL ≤ 35.000 TL" in sent_hit
    assert "ACİL FIRSAT" not in sent_hit
    # Wish remains active with the exact same target price
    assert await db.get_wish(wid_target) == Wish(
        id=wid_target, query="PS5 Pro", target_price=35000.0, target_currency="TL"
    )

    # 4) Wish with target price and !acil tag keeps opt-in urgent prefix
    wid_urgent = await db.add_wish("RTX 5080 !acil", target_price=55000.0, target_currency="TL")
    bot.send_message.reset_mock()
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid_urgent, reason="RTX deal", price=52000.0, currency="TL"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=13,
            text="RTX 5080 52.000 TL",
            entity_urls=[],
            is_muted=False,
            urgent_repeat_delay=0.0,
        )
    await asyncio.sleep(0.01)
    assert bot.send_message.await_count == 2
    sent_urgent = bot.send_message.await_args_list[0].kwargs["text"]
    assert "ACİL FIRSAT" in sent_urgent
    assert "🎯 Hedef Tuttu: 52.000 TL ≤ 55.000 TL" in sent_urgent


@pytest.mark.asyncio
async def test_listener_with_real_ai_matcher_hybrid_price_filtering(tmp_path, monkeypatch) -> None:
    db = Database(str(tmp_path / "hybrid.db"))
    await db.init()
    await db.add_channel("@deals")
    wid = await db.add_wish("PS5 Pro", target_price=35000.0, target_currency="TL")

    fake_settings = SimpleNamespace(
        language="tr",
        default_currency="TL",
        allowed_user_id=1001,
        notify_user_ids=[1001],
        ai_model="gemini/gemini-3.5-flash-lite",
        ai_api_key="",
        ai_api_base=None,
        ai_max_concurrency=3,
    )
    monkeypatch.setattr("src.config.settings", fake_settings)

    bot = SimpleNamespace(send_message=AsyncMock())

    # LLM returns semantic match with checkout price > target in TRY -> deterministic filter suppresses
    over_resp = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=f'{{"match": true, "wish_id": {wid}, "price": "41.500", "currency": "TRY", "reason": "Sepette indirim"}}'
                )
            )
        ]
    )
    with (
        patch("src.ai_matcher.acompletion", new=AsyncMock(return_value=over_resp)),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=20,
            text="PS5 Pro 50.000 TL yerine kuponla 41.500 TL (6x 6.916 TL)",
            entity_urls=[],
            is_muted=False,
        )
    assert bot.send_message.await_count == 0

    # LLM returns semantic match with checkout price <= target using ₺ -> notifies with normalized TL badge
    hit_resp = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=f'{{"match": true, "wish_id": {wid}, "price": 34500, "currency": "₺", "reason": "Kuponla hedef altinda"}}'
                )
            )
        ]
    )
    with (
        patch("src.ai_matcher.acompletion", new=AsyncMock(return_value=hit_resp)),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=21,
            text="PS5 Pro 44.000 TL yerine kuponla 34.500 TL",
            entity_urls=[],
            is_muted=False,
        )
    assert bot.send_message.await_count == 1
    assert "🎯 Hedef Tuttu: 34.500 TL ≤ 35.000 TL" in bot.send_message.await_args.kwargs["text"]


def test_parse_target_arg_set_clear_and_invalid() -> None:
    assert parse_target_arg("35.000 TL") == ParsedTargetArg(
        clear=False, target_price=35000.0, target_currency="TL"
    )
    assert parse_target_arg("600$") == ParsedTargetArg(
        clear=False, target_price=600.0, target_currency="USD"
    )
    assert parse_target_arg("<= $1,200") == ParsedTargetArg(
        clear=False, target_price=1200.0, target_currency="USD"
    )
    assert parse_target_arg("45k", default_currency="TL") == ParsedTargetArg(
        clear=False, target_price=45000.0, target_currency="TL"
    )
    for clear_kw in ("clear", "kaldir", "kaldır", "sil", "none", "0"):
        assert parse_target_arg(clear_kw) == ParsedTargetArg(clear=True)
    for invalid in ("", "-500", "-500 TL", "0 TL", "abc", "35000 extra words"):
        assert parse_target_arg(invalid) is None


@pytest.mark.asyncio
async def test_bot_target_command_and_target_preserving_edit(tmp_path, monkeypatch) -> None:
    db = Database(str(tmp_path / "bot_target.db"))
    await db.init()

    monkeypatch.setattr(
        "src.config.settings", SimpleNamespace(language="tr", default_currency="TL")
    )
    wid = await db.add_wish("PS5 Pro")

    # 1) /hedef sets target price
    msg_set = SimpleNamespace(text=f"/hedef {wid} 35.000 TL", answer=AsyncMock())
    await cmd_target(msg_set, db)
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro", target_price=35000.0, target_currency="TL"
    )
    assert "35.000 TL" in msg_set.answer.await_args.args[0]

    # 2) /duzenle without inline price preserves target price
    msg_edit_text = SimpleNamespace(text=f"/duzenle {wid} PS5 Pro 2TB", answer=AsyncMock())
    await cmd_edit(msg_edit_text, db)
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro 2TB", target_price=35000.0, target_currency="TL"
    )

    # 3) /duzenle with inline price updates and strips target price
    msg_edit_price = SimpleNamespace(text=f"/duzenle {wid} PS5 Pro Slim <= 600$", answer=AsyncMock())
    await cmd_edit(msg_edit_price, db)
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro Slim", target_price=600.0, target_currency="USD"
    )
    assert "600 USD" in msg_edit_price.answer.await_args.args[0]

    # 4) /hedef with invalid value rejects and preserves existing target
    msg_bad = SimpleNamespace(text=f"/hedef {wid} -500", answer=AsyncMock())
    await cmd_target(msg_bad, db)
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro Slim", target_price=600.0, target_currency="USD"
    )
    assert "/hedef" in msg_bad.answer.await_args.args[0]

    # 5) /hedef clear removes target price
    msg_clear = SimpleNamespace(text=f"/hedef {wid} kaldir", answer=AsyncMock())
    await cmd_target(msg_clear, db)
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro Slim", target_price=None, target_currency=None
    )

    # 6) /target on non-existent wish reports not found
    msg_missing = SimpleNamespace(text="/target 999 500$", answer=AsyncMock())
    await cmd_target(msg_missing, db)
    assert "#999" in msg_missing.answer.await_args.args[0]


def test_evaluate_target_price_fail_open_warnings() -> None:
    missing = evaluate_target_price(
        target_price=35000.0,
        target_currency="TL",
        deal_price=None,
        deal_currency="TL",
    )
    assert missing.status is TargetDecisionStatus.PRICE_MISSING
    assert missing.should_notify is True
    assert missing.target_price == 35000.0
    assert missing.target_currency == "TL"

    non_positive = evaluate_target_price(
        target_price=35000.0,
        target_currency="TL",
        deal_price=0.0,
        deal_currency="TL",
    )
    assert non_positive.status is TargetDecisionStatus.PRICE_MISSING
    assert non_positive.should_notify is True

    mismatch = evaluate_target_price(
        target_price=35000.0,
        target_currency="TL",
        deal_price=899.0,
        deal_currency="$",
    )
    assert mismatch.status is TargetDecisionStatus.CURRENCY_MISMATCH
    assert mismatch.should_notify is True
    assert mismatch.deal_currency == "USD"
    assert mismatch.target_currency == "TL"


@pytest.mark.asyncio
async def test_listener_fail_open_warnings_for_missing_price_and_currency_mismatch(
    tmp_path, monkeypatch
) -> None:
    db = Database(str(tmp_path / "warnings.db"))
    await db.init()
    await db.add_channel("@deals")
    wid = await db.add_wish("PS5 Pro", target_price=35000.0, target_currency="TL")

    monkeypatch.setattr(
        "src.config.settings",
        SimpleNamespace(
            language="tr",
            default_currency="TL",
            allowed_user_id=1001,
            notify_user_ids=[1001],
        ),
    )
    bot = SimpleNamespace(send_message=AsyncMock())

    # 1) Missing price -> notifies with warning badge, records match, keeps wish active
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid, reason="PS5 Pro linki", price=None, currency="TL"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=30,
            text="PS5 Pro indirimde, fiyat için linke tıkla!",
            entity_urls=[],
            is_muted=False,
        )
    assert bot.send_message.await_count == 1
    sent_missing = bot.send_message.await_args.kwargs["text"]
    assert "⚠️" in sent_missing
    assert "35.000 TL" in sent_missing
    assert len(await db.list_recent_matches()) == 1
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro", target_price=35000.0, target_currency="TL"
    )

    # 2) Currency mismatch -> notifies with warning badge (EN check too), records match, keeps wish active
    monkeypatch.setattr(
        "src.config.settings",
        SimpleNamespace(
            language="en",
            default_currency="TL",
            allowed_user_id=1001,
            notify_user_ids=[1001],
        ),
    )
    bot.send_message.reset_mock()
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid, reason="US deal", price=899.0, currency="USD"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=31,
            text="PS5 Pro $899 on Amazon US",
            entity_urls=[],
            is_muted=False,
        )
    assert bot.send_message.await_count == 1
    sent_mismatch = bot.send_message.await_args.kwargs["text"]
    assert "⚠️" in sent_mismatch
    assert "899 USD" in sent_mismatch
    assert "35,000 TL" in sent_mismatch
    assert len(await db.list_recent_matches()) == 2
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro", target_price=35000.0, target_currency="TL"
    )


@pytest.mark.asyncio
async def test_listener_above_target_records_price_history_and_filters_before_mute(
    tmp_path, monkeypatch
) -> None:
    db = Database(str(tmp_path / "history_mute.db"))
    await db.init()
    await db.add_channel("@deals")
    wid = await db.add_wish("PS5 Pro", target_price=35000.0, target_currency="TL")

    monkeypatch.setattr(
        "src.config.settings",
        SimpleNamespace(
            language="tr",
            default_currency="TL",
            allowed_user_id=1001,
            notify_user_ids=[1001],
        ),
    )
    bot = SimpleNamespace(send_message=AsyncMock())

    # 1) Above-target while unmuted -> no alert, no match, BUT price_history recorded!
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid, reason="Normal indirim", price=42000.0, currency="TRY"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=40,
            text="PS5 Pro 42.000 TL",
            entity_urls=[],
            is_muted=False,
        )
    assert bot.send_message.await_count == 0
    assert await db.list_recent_matches() == []
    assert await db.pop_missed_deals() == []
    stats = await db.get_price_stats(wid, "TL")
    assert stats["last_price"] == 42000.0
    assert stats["min_30d"] == 42000.0

    # 2) Above-target while muted -> excluded from missed_deals (/ozet), still updates price_history
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid, reason="Hala pahali", price=39000.0, currency="TL"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=41,
            text="PS5 Pro 39.000 TL",
            entity_urls=[],
            is_muted=True,
        )
    assert bot.send_message.await_count == 0
    assert await db.pop_missed_deals() == []
    assert (await db.get_price_stats(wid, "TL"))["min_30d"] == 39000.0

    # 3) Eligible deals while muted (target met + missing-price warning) enter missed_deals
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid, reason="Super firsat", price=34000.0, currency="TL"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=42,
            text="PS5 Pro 34.000 TL",
            entity_urls=[],
            is_muted=True,
        )
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid, reason="Fiyatsiz link", price=None, currency="TL"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=43,
            text="PS5 Pro linkte indirimde",
            entity_urls=[],
            is_muted=True,
        )
    missed = await db.pop_missed_deals()
    assert len(missed) == 2
    assert "Hedef Tuttu" in missed[0][4]
    assert "⚠️" in missed[1][4]

    # 4) Subsequent live target-hit benefits from recorded price_history (lowest in 6 months badge!)
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid, reason="Dip fiyat", price=33000.0, currency="TL"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=44,
            text="PS5 Pro 33.000 TL",
            entity_urls=[],
            is_muted=False,
        )
    assert bot.send_message.await_count == 1
    live_text = bot.send_message.await_args.kwargs["text"]
    assert "🎯 Hedef Tuttu: 33.000 TL ≤ 35.000 TL" in live_text
    assert "Son 6 ayın en düşüğü!" in live_text


@pytest.mark.asyncio
async def test_bot_test_command_covers_all_target_price_outcomes_as_dry_run(
    tmp_path, monkeypatch
) -> None:
    db = Database(str(tmp_path / "bot_test_cmd.db"))
    await db.init()
    wid_plain = await db.add_wish("Macbook Pro M5")
    wid_target = await db.add_wish("PS5 Pro", target_price=35000.0, target_currency="TL")

    monkeypatch.setattr(
        "src.config.settings", SimpleNamespace(language="tr", default_currency="TL")
    )

    # 1) No semantic match
    msg = SimpleNamespace(text="/test Kılıf 100 TL", answer=AsyncMock())
    with patch("src.bot.evaluate_deal", new=AsyncMock(return_value=MatchResult(matched=False))):
        await cmd_test(msg, db)
    assert "EŞLEŞME YOK" in msg.answer.await_args_list[-1].args[0]

    # 2) Targetless wish matches & notifies
    msg = SimpleNamespace(text="/test Macbook Pro M5 90000 TL", answer=AsyncMock())
    with patch(
        "src.bot.evaluate_deal",
        new=AsyncMock(
            return_value=MatchResult(
                matched=True, wish_id=wid_plain, reason="M5 eslesti", price=90000.0, currency="TL"
            )
        ),
    ):
        await cmd_test(msg, db)
    reply = msg.answer.await_args_list[-1].args[0]
    assert "EŞLEŞME BULUNDU" in reply
    assert "Macbook Pro M5" in reply

    # 3) Targeted wish: target met
    msg = SimpleNamespace(text="/test PS5 Pro 34.000 TL", answer=AsyncMock())
    with patch(
        "src.bot.evaluate_deal",
        new=AsyncMock(
            return_value=MatchResult(
                matched=True, wish_id=wid_target, reason="Ucuz", price=34000.0, currency="TL"
            )
        ),
    ):
        await cmd_test(msg, db)
    reply = msg.answer.await_args_list[-1].args[0]
    assert "EŞLEŞME BULUNDU" in reply
    assert "🎯 Hedef Tuttu: 34.000 TL ≤ 35.000 TL" in reply

    # 4) Targeted wish: missing price warning
    msg = SimpleNamespace(text="/test PS5 Pro linkte", answer=AsyncMock())
    with patch(
        "src.bot.evaluate_deal",
        new=AsyncMock(
            return_value=MatchResult(
                matched=True, wish_id=wid_target, reason="Linkte indirim", price=None, currency="TL"
            )
        ),
    ):
        await cmd_test(msg, db)
    reply = msg.answer.await_args_list[-1].args[0]
    assert "EŞLEŞME BULUNDU" in reply
    assert "⚠️" in reply and "35.000 TL" in reply

    # 5) Targeted wish: currency mismatch warning (verify EN too)
    monkeypatch.setattr(
        "src.config.settings", SimpleNamespace(language="en", default_currency="TL")
    )
    msg = SimpleNamespace(text="/test PS5 Pro $899", answer=AsyncMock())
    with patch(
        "src.bot.evaluate_deal",
        new=AsyncMock(
            return_value=MatchResult(
                matched=True, wish_id=wid_target, reason="US listing", price=899.0, currency="USD"
            )
        ),
    ):
        await cmd_test(msg, db)
    reply = msg.answer.await_args_list[-1].args[0]
    assert "MATCH" in reply
    assert "⚠️" in reply and "899 USD" in reply and "35,000 TL" in reply

    # 6) Targeted wish: filtered out because deal_price > target_price (both EN and TR)
    msg = SimpleNamespace(text="/test PS5 Pro 42000 TL", answer=AsyncMock())
    with patch(
        "src.bot.evaluate_deal",
        new=AsyncMock(
            return_value=MatchResult(
                matched=True, wish_id=wid_target, reason="Over budget", price=42000.0, currency="TL"
            )
        ),
    ):
        await cmd_test(msg, db)
    reply_en = msg.answer.await_args_list[-1].args[0]
    assert "42,000 TL" in reply_en and "35,000 TL" in reply_en
    assert "MATCH!" not in reply_en

    monkeypatch.setattr(
        "src.config.settings", SimpleNamespace(language="tr", default_currency="TL")
    )
    msg = SimpleNamespace(text="/test PS5 Pro 42000 TL", answer=AsyncMock())
    with patch(
        "src.bot.evaluate_deal",
        new=AsyncMock(
            return_value=MatchResult(
                matched=True, wish_id=wid_target, reason="Bütçe üstü", price=42000.0, currency="TL"
            )
        ),
    ):
        await cmd_test(msg, db)
    reply_tr = msg.answer.await_args_list[-1].args[0]
    assert "42.000 TL" in reply_tr and "35.000 TL" in reply_tr
    assert "EŞLEŞME BULUNDU" not in reply_tr

    # Dry-run check: zero mutations to matches, price_history, missed_deals
    assert await db.list_recent_matches() == []
    assert await db.pop_missed_deals() == []
    assert (await db.get_price_stats(wid_target, "TL"))["last_price"] is None
    assert (await db.get_price_stats(wid_plain, "TL"))["last_price"] is None


def test_review_hardening_dual_currency_and_invalid_target_price() -> None:
    # Contradictory dual currencies are rejected
    assert parse_target_arg("$600 TL") is None
    assert parse_wish_input("Monitor < $600 TL") == ParsedWishInput(
        query="Monitor < $600 TL", target_price=None, target_currency=None
    )
    # Matching dual currency ($600 USD) still parses cleanly
    assert parse_target_arg("$600 USD") == ParsedTargetArg(
        clear=False, target_price=600.0, target_currency="USD"
    )
    # Corrupted non-positive or non-finite target_price fails safe as NO_TARGET
    for bad_target in (0.0, -100.0, float("nan"), float("inf")):
        dec = evaluate_target_price(
            target_price=bad_target,
            target_currency="TL",
            deal_price=35000.0,
            deal_currency="TL",
        )
        assert dec.status is TargetDecisionStatus.NO_TARGET
        assert dec.should_notify is True


@pytest.mark.asyncio
async def test_review_hardening_listener_zero_price_and_edit_invalid_inline_target(
    tmp_path, monkeypatch
) -> None:
    db = Database(str(tmp_path / "hardening.db"))
    await db.init()
    await db.add_channel("@deals")
    wid = await db.add_wish("PS5 Pro", target_price=35000.0, target_currency="TL")
    await db.record_price(wid, 40000.0, "TL", "deals")

    monkeypatch.setattr(
        "src.config.settings",
        SimpleNamespace(
            language="tr",
            default_currency="TL",
            allowed_user_id=1001,
            notify_user_ids=[1001],
        ),
    )

    # 1) Zero deal price must NOT trigger "Son 6 ayın en düşüğü!" badge
    bot = SimpleNamespace(send_message=AsyncMock())
    with (
        patch(
            "src.listener.evaluate_deal",
            new=AsyncMock(
                return_value=MatchResult(
                    matched=True, wish_id=wid, reason="Fiyat belirsiz", price=0.0, currency="TL"
                )
            ),
        ),
        patch("src.listener.resolve_first_product_link", new=AsyncMock(return_value=None)),
    ):
        await handle_deal_message(
            db=db,
            bot=bot,
            matched_channel="deals",
            username="deals",
            message_id=50,
            text="PS5 Pro indirimde",
            entity_urls=[],
            is_muted=False,
        )
    sent = bot.send_message.await_args.kwargs["text"]
    assert "⚠️ Fiyat tespit edilemedi" in sent
    assert "en düşüğü" not in sent

    # 2) /duzenle with invalid inline target (< 0 TL) warns and does NOT corrupt query
    msg_bad_edit = SimpleNamespace(text=f"/duzenle {wid} PS5 Pro < 0 TL", answer=AsyncMock())
    await cmd_edit(msg_bad_edit, db)
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro", target_price=35000.0, target_currency="TL"
    )
    assert f"/hedef {wid} kaldir" in msg_bad_edit.answer.await_args.args[0]
