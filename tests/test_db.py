from datetime import datetime, timedelta, timezone
import pytest
from src.db import Database, format_channel_display, normalize_channel


@pytest.mark.asyncio
async def test_wishes_crud(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    await db.init()

    wid = await db.add_wish("Macbook Pro M5 Pro+")
    assert wid == 1
    assert await db.list_wishes() == [(1, "Macbook Pro M5 Pro+")]

    assert await db.get_wish(1) == (1, "Macbook Pro M5 Pro+")
    assert await db.update_wish(1, "Macbook Pro M5 Pro+ < 90000 TL") is True
    assert await db.update_wish(999, "Non-existent") is False
    assert await db.list_wishes() == [(1, "Macbook Pro M5 Pro+ < 90000 TL")]

    assert await db.remove_wish(1) is True
    assert await db.remove_wish(1) is False
    assert await db.list_wishes() == []


@pytest.mark.asyncio
async def test_channels_public_and_private(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    await db.init()

    assert normalize_channel("@IndirimKaplani") == "indirimkaplani"
    assert normalize_channel("-1001234567890") == "-1001234567890"
    assert format_channel_display("indirimkaplani") == "@indirimkaplani"
    assert format_channel_display("-1001234567890") == "-1001234567890"

    assert await db.add_channel("@IndirimKaplani") is True
    assert await db.add_channel("indirimkaplani") is False
    assert await db.add_channel("-1001234567890") is True

    channels = await db.list_channels()
    assert channels == ["indirimkaplani", "-1001234567890"]

    assert await db.remove_channel("-1001234567890") is True
    assert await db.list_channels() == ["indirimkaplani"]


@pytest.mark.asyncio
async def test_pause_and_mute_expiry(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    await db.init()

    assert await db.is_effectively_paused() is False

    await db.set_paused(True)
    assert await db.is_effectively_paused() is True

    await db.set_paused(False)
    assert await db.is_effectively_paused() is False

    # Future mute
    await db.set_muted_until(datetime.now(timezone.utc) + timedelta(minutes=10))
    assert await db.is_effectively_paused() is True

    # Resume clears mute
    await db.set_paused(False)
    assert await db.is_effectively_paused() is False

    # Expired mute auto-clears
    await db.set_muted_until(datetime.now(timezone.utc) - timedelta(seconds=5))
    assert await db.is_effectively_paused() is False
    assert await db.get_muted_until() is None


@pytest.mark.asyncio
async def test_match_history(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    await db.init()

    await db.record_match(
        wish_query="Macbook Pro M5 Pro+",
        channel="indirimkaplani",
        message_link="https://t.me/indirimkaplani/42",
        reason="Matches M5 Max tier",
    )
    matches = await db.list_recent_matches(limit=5)
    assert len(matches) == 1
    assert matches[0][1] == "Macbook Pro M5 Pro+"
    assert matches[0][2] == "indirimkaplani"
    assert matches[0][3] == "https://t.me/indirimkaplani/42"
