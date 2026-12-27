from datetime import datetime, timedelta, timezone
import aiosqlite
import pytest
from src.db import Database, Wish, format_channel_display, normalize_channel


@pytest.mark.asyncio
async def test_wishes_crud(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    await db.init()

    wid = await db.add_wish("Macbook Pro M5 Pro+")
    assert wid == 1
    assert await db.list_wishes() == [
        Wish(id=1, query="Macbook Pro M5 Pro+", target_price=None, target_currency=None)
    ]

    wid2 = await db.add_wish("PS5 Pro", target_price=35000.0, target_currency="TL")
    assert wid2 == 2
    assert await db.get_wish(2) == Wish(
        id=2, query="PS5 Pro", target_price=35000.0, target_currency="TL"
    )

    assert await db.get_wish(1) == Wish(
        id=1, query="Macbook Pro M5 Pro+", target_price=None, target_currency=None
    )
    assert await db.update_wish(1, "Macbook Pro M5 Pro+ 32GB") is True
    assert await db.update_wish(999, "Non-existent") is False
    assert await db.get_wish(1) == Wish(
        id=1, query="Macbook Pro M5 Pro+ 32GB", target_price=None, target_currency=None
    )

    assert await db.remove_wish(1) is True
    assert await db.remove_wish(1) is False
    assert await db.list_wishes() == [
        Wish(id=2, query="PS5 Pro", target_price=35000.0, target_currency="TL")
    ]


@pytest.mark.asyncio
async def test_legacy_wishes_migration_preserves_existing_rows(tmp_path):
    db_file = str(tmp_path / "legacy.db")
    async with aiosqlite.connect(db_file) as conn:
        await conn.execute(
            """
            CREATE TABLE wishes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        await conn.execute(
            "INSERT INTO wishes (query) VALUES (?)", ("Macbook Pro < 600$",)
        )
        await conn.commit()

    db = Database(db_file)
    await db.init()
    # Second init must be idempotent
    await db.init()

    wishes = await db.list_wishes()
    assert wishes == [
        Wish(id=1, query="Macbook Pro < 600$", target_price=None, target_currency=None)
    ]

    new_id = await db.add_wish("OLED Monitor", target_price=600.0, target_currency="USD")
    assert await db.get_wish(new_id) == Wish(
        id=new_id, query="OLED Monitor", target_price=600.0, target_currency="USD"
    )


@pytest.mark.asyncio
async def test_set_wish_target_and_target_preserving_update(tmp_path):
    db = Database(str(tmp_path / "target_ops.db"))
    await db.init()

    wid = await db.add_wish("PS5 Pro")
    assert await db.set_wish_target(wid, 35000.0, "TL") is True
    assert await db.set_wish_target(999, 35000.0, "TL") is False
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro", target_price=35000.0, target_currency="TL"
    )

    # Text-only update preserves existing target
    assert await db.update_wish(wid, "PS5 Pro 2TB") is True
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro 2TB", target_price=35000.0, target_currency="TL"
    )

    # Explicit target update replaces target
    assert (
        await db.update_wish(
            wid, "PS5 Pro 2TB Digital", target_price=32000.0, target_currency="TL", update_target=True
        )
        is True
    )
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro 2TB Digital", target_price=32000.0, target_currency="TL"
    )

    # Clear target resets both target_price and target_currency to None
    assert await db.set_wish_target(wid, None, None) is True
    assert await db.get_wish(wid) == Wish(
        id=wid, query="PS5 Pro 2TB Digital", target_price=None, target_currency=None
    )

    # add_wish enforces null currency when target_price is None
    wid_no_target = await db.add_wish("Kindle", target_price=None, target_currency="TL")
    assert await db.get_wish(wid_no_target) == Wish(
        id=wid_no_target, query="Kindle", target_price=None, target_currency=None
    )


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
