from datetime import datetime, timezone
from pathlib import Path
import aiosqlite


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
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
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
                "INSERT OR IGNORE INTO state (key, value) VALUES ('paused', '0')"
            )
            await db.commit()

    async def add_wish(self, query: str) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "INSERT INTO wishes (query) VALUES (?)", (query.strip(),)
            )
            await db.commit()
            return cursor.lastrowid or 0

    async def list_wishes(self) -> list[tuple[int, str]]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, query FROM wishes ORDER BY id ASC"
            )
            rows = await cursor.fetchall()
            return [(int(r[0]), str(r[1])) for r in rows]

    async def remove_wish(self, wish_id: int) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "DELETE FROM wishes WHERE id = ?", (wish_id,)
            )
            await db.commit()
            return cursor.rowcount > 0

    async def get_wish(self, wish_id: int) -> tuple[int, str] | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, query FROM wishes WHERE id = ?", (wish_id,)
            )
            row = await cursor.fetchone()
            return (int(row[0]), str(row[1])) if row else None

    async def update_wish(self, wish_id: int, new_query: str) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "UPDATE wishes SET query = ? WHERE id = ?",
                (new_query.strip(), wish_id),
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
