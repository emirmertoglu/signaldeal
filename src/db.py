from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import aiosqlite


@dataclass(frozen=True)
class Wish:
    id: int
    query: str
    target_price: float | None = None
    target_currency: str | None = None


def normalize_channel(channel: str) -> str:
    clean = channel.strip()
    if clean.startswith("@"):
        return clean.lstrip("@").lower()
    # Preserve numeric private channel IDs (e.g. -1001234567890)
    if clean.lstrip("-").isdigit():
        return clean
    return clean.lower()


def format_channel_display(channel: str) -> str:
    if channel.lstrip("-").isdigit():
        return channel
    return f"@{channel}"


class Database:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    async def init(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS wishes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    target_price REAL,
                    target_currency TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cur_cols = await db.execute("PRAGMA table_info(wishes)")
            existing_cols = {str(row[1]) for row in await cur_cols.fetchall()}
            if "target_price" not in existing_cols:
                await db.execute("ALTER TABLE wishes ADD COLUMN target_price REAL")
            if "target_currency" not in existing_cols:
                await db.execute("ALTER TABLE wishes ADD COLUMN target_currency TEXT")
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS channels (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel TEXT NOT NULL UNIQUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS matches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    wish_query TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    message_link TEXT NOT NULL DEFAULT '',
                    reason TEXT NOT NULL DEFAULT '',
                    matched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS price_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    wish_id INTEGER NOT NULL,
                    price REAL NOT NULL,
                    currency TEXT NOT NULL DEFAULT 'TL',
                    channel TEXT NOT NULL DEFAULT '',
                    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS missed_deals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    wish_query TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    message_link TEXT NOT NULL DEFAULT '',
                    reason TEXT NOT NULL DEFAULT '',
                    snippet TEXT NOT NULL DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            await db.execute(
                "INSERT OR IGNORE INTO state (key, value) VALUES ('paused', '0')"
            )
            await db.commit()

    async def add_wish(
        self,
        query: str,
        target_price: float | None = None,
        target_currency: str | None = None,
    ) -> int:
        curr = target_currency if target_price is not None else None
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "INSERT INTO wishes (query, target_price, target_currency) VALUES (?, ?, ?)",
                (query.strip(), target_price, curr),
            )
            await db.commit()
            return cursor.lastrowid or 0

    async def list_wishes(self) -> list[Wish]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, query, target_price, target_currency FROM wishes ORDER BY id ASC"
            )
            rows = await cursor.fetchall()
            return [
                Wish(
                    id=int(r[0]),
                    query=str(r[1]),
                    target_price=float(r[2]) if r[2] is not None else None,
                    target_currency=str(r[3]) if r[3] is not None else None,
                )
                for r in rows
            ]

    async def remove_wish(self, wish_id: int) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "DELETE FROM wishes WHERE id = ?", (wish_id,)
            )
            await db.commit()
            return cursor.rowcount > 0

    async def get_wish(self, wish_id: int) -> Wish | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, query, target_price, target_currency FROM wishes WHERE id = ?",
                (wish_id,),
            )
            row = await cursor.fetchone()
            if not row:
                return None
            return Wish(
                id=int(row[0]),
                query=str(row[1]),
                target_price=float(row[2]) if row[2] is not None else None,
                target_currency=str(row[3]) if row[3] is not None else None,
            )

    async def update_wish(
        self,
        wish_id: int,
        new_query: str,
        target_price: float | None = None,
        target_currency: str | None = None,
        update_target: bool = False,
    ) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            if update_target:
                curr = target_currency if target_price is not None else None
                cursor = await db.execute(
                    "UPDATE wishes SET query = ?, target_price = ?, target_currency = ? WHERE id = ?",
                    (new_query.strip(), target_price, curr, wish_id),
                )
            else:
                cursor = await db.execute(
                    "UPDATE wishes SET query = ? WHERE id = ?",
                    (new_query.strip(), wish_id),
                )
            await db.commit()
            return cursor.rowcount > 0

    async def set_wish_target(
        self,
        wish_id: int,
        target_price: float | None,
        target_currency: str | None = None,
    ) -> bool:
        curr = target_currency if target_price is not None else None
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "UPDATE wishes SET target_price = ?, target_currency = ? WHERE id = ?",
                (target_price, curr, wish_id),
            )
            await db.commit()
            return cursor.rowcount > 0

    async def add_channel(self, channel: str) -> bool:
        clean = normalize_channel(channel)
        async with aiosqlite.connect(self.db_path) as db:
            try:
                await db.execute(
                    "INSERT INTO channels (channel) VALUES (?)", (clean,)
                )
                await db.commit()
                return True
            except aiosqlite.IntegrityError:
                return False

    async def list_channels(self) -> list[str]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT channel FROM channels ORDER BY id ASC"
            )
            rows = await cursor.fetchall()
            return [str(r[0]) for r in rows]

    async def remove_channel(self, channel: str) -> bool:
        clean = normalize_channel(channel)
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "DELETE FROM channels WHERE channel = ?", (clean,)
            )
            await db.commit()
            return cursor.rowcount > 0

    async def is_paused(self) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT value FROM state WHERE key = 'paused'"
            )
            row = await cursor.fetchone()
            return bool(row and row[0] == "1")

    async def set_paused(self, paused: bool) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO state (key, value) VALUES ('paused', ?)",
                ("1" if paused else "0",),
            )
            if not paused:
                await db.execute("DELETE FROM state WHERE key = 'muted_until'")
            await db.commit()

    async def set_muted_until(self, until: datetime | None) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            if until is None:
                await db.execute("DELETE FROM state WHERE key = 'muted_until'")
            else:
                iso = until.astimezone(timezone.utc).isoformat()
                await db.execute(
                    "INSERT OR REPLACE INTO state (key, value) VALUES ('muted_until', ?)",
                    (iso,),
                )
            await db.commit()

    async def get_muted_until(self) -> datetime | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT value FROM state WHERE key = 'muted_until'"
            )
            row = await cursor.fetchone()
            if not row or not row[0]:
                return None
            try:
                return datetime.fromisoformat(str(row[0]))
            except ValueError:
                return None

    async def is_effectively_paused(self) -> bool:
        if await self.is_paused():
            return True
        muted_until = await self.get_muted_until()
        if muted_until is None:
            return False
        now = datetime.now(timezone.utc)
        if now < muted_until:
            return True
        await self.set_muted_until(None)
        return False

    async def record_match(
        self,
        wish_query: str,
        channel: str,
        message_link: str,
        reason: str,
    ) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                INSERT INTO matches (wish_query, channel, message_link, reason)
                VALUES (?, ?, ?, ?)
                """,
                (wish_query, channel, message_link, reason),
            )
            await db.commit()
            return cursor.lastrowid or 0

    async def list_recent_matches(
        self, limit: int = 10
    ) -> list[tuple[int, str, str, str, str, str]]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT id, wish_query, channel, message_link, reason, matched_at
                FROM matches
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cursor.fetchall()
            return [
                (
                    int(r[0]),
                    str(r[1]),
                    str(r[2]),
                    str(r[3]),
                    str(r[4]),
                    str(r[5]),
                )
                for r in rows
            ]

    async def is_muted_only(self) -> bool:
        """Returns True if temporarily muted (/mute) and not manually paused (/pause)."""
        if await self.is_paused():
            return False
        muted_until = await self.get_muted_until()
        if not muted_until:
            return False
        return muted_until > datetime.now(timezone.utc)

    async def record_price(
        self,
        wish_id: int,
        price: float,
        currency: str = "TL",
        channel: str = "",
    ) -> None:
        if price <= 0:
            return
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO price_history (wish_id, price, currency, channel)
                VALUES (?, ?, ?, ?)
                """,
                (wish_id, float(price), currency.upper(), channel),
            )
            await db.commit()

    async def get_price_stats(
        self, wish_id: int, currency: str = "TL"
    ) -> dict[str, float | None]:
        """Returns min_30d, min_180d, and last_price for a wish_id in the given currency."""
        async with aiosqlite.connect(self.db_path) as db:
            cur_30 = await db.execute(
                """
                SELECT MIN(price) FROM price_history
                WHERE wish_id = ? AND currency = ?
                  AND recorded_at >= datetime('now', '-30 days')
                """,
                (wish_id, currency.upper()),
            )
            min_30d = (await cur_30.fetchone())[0]

            cur_180 = await db.execute(
                """
                SELECT MIN(price) FROM price_history
                WHERE wish_id = ? AND currency = ?
                  AND recorded_at >= datetime('now', '-180 days')
                """,
                (wish_id, currency.upper()),
            )
            min_180d = (await cur_180.fetchone())[0]

            cur_last = await db.execute(
                """
                SELECT price FROM price_history
                WHERE wish_id = ? AND currency = ?
                ORDER BY id DESC LIMIT 1
                """,
                (wish_id, currency.upper()),
            )
            last_row = await cur_last.fetchone()
            last_price = float(last_row[0]) if last_row else None

            return {
                "min_30d": float(min_30d) if min_30d is not None else None,
                "min_180d": float(min_180d) if min_180d is not None else None,
                "last_price": last_price,
            }

    async def record_missed_deal(
        self,
        wish_query: str,
        channel: str,
        message_link: str,
        reason: str,
        snippet: str,
    ) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                INSERT INTO missed_deals (wish_query, channel, message_link, reason, snippet)
                VALUES (?, ?, ?, ?, ?)
                """,
                (wish_query, channel, message_link, reason, snippet[:300]),
            )
            await db.commit()
            return cursor.lastrowid or 0

    async def pop_missed_deals(
        self, limit: int = 20
    ) -> list[tuple[int, str, str, str, str, str]]:
        """Fetches and deletes pending missed deals atomically."""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT id, wish_query, channel, message_link, reason, created_at
                FROM missed_deals
                ORDER BY id ASC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cursor.fetchall()
            if rows:
                ids = [int(r[0]) for r in rows]
                placeholders = ",".join("?" for _ in ids)
                await db.execute(
                    f"DELETE FROM missed_deals WHERE id IN ({placeholders})",
                    ids,
                )
                await db.commit()
            return [
                (
                    int(r[0]),
                    str(r[1]),
                    str(r[2]),
                    str(r[3]),
                    str(r[4]),
                    str(r[5]),
                )
                for r in rows
            ]
