from pathlib import Path
import aiosqlite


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

    async def add_channel(self, channel: str) -> bool:
        clean = channel.strip().lstrip("@").lower()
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
        clean = channel.strip().lstrip("@").lower()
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
            await db.commit()
