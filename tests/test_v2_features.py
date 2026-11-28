import pytest
from src.db import Database
from src.stock_checker import parse_stock_from_html
from src.url_resolver import extract_asin, extract_urls


def test_extract_urls_and_asin() -> None:
    text = "Süper fırsat! https://www.amazon.com.tr/dp/B0D1234567/ref=sr_1_1?tag=x ve https://t.me/kanal/12"
    urls = extract_urls(text)
    assert len(urls) == 2
    assert extract_asin(urls[0]) == "B0D1234567"
    assert extract_asin("https://example.com/no-asin") is None


def test_parse_stock_from_html() -> None:
    assert parse_stock_from_html("<button>Sepete Ekle</button>") == "in_stock"
    assert parse_stock_from_html("<div>Şu anda mevcut değil.</div>") == "out_of_stock"
    assert parse_stock_from_html("<div>Robot Check CAPTCHA</div>") == "unknown"


@pytest.mark.asyncio
async def test_price_history_and_missed_deals(tmp_path) -> None:
    db = Database(str(tmp_path / "test.db"))
    await db.init()

    wish_id = await db.add_wish("Macbook Pro !acil")
    await db.record_price(wish_id, 50000.0, "TL", "ch1")
    await db.record_price(wish_id, 45000.0, "TL", "ch1")

    stats = await db.get_price_stats(wish_id, "TL")
    assert stats["min_30d"] == 45000.0
    assert stats["min_180d"] == 45000.0
    assert stats["last_price"] == 45000.0

    await db.record_missed_deal(
        wish_query="Macbook Pro",
        channel="@test",
        message_link="https://t.me/test/1",
        reason="Ucuz",
        snippet="Macbook Pro 45000 TL",
    )
    popped = await db.pop_missed_deals()
    assert len(popped) == 1
    assert popped[0][1] == "Macbook Pro"
    assert await db.pop_missed_deals() == []
