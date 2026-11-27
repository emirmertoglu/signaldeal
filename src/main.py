import asyncio
import logging
from .bot import register_commands, setup_bot
from .config import settings
from .db import Database
from .listener import create_listener

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("signaldeal")


async def main() -> None:
    db = Database(settings.db_path)
    await db.init()

    bot, dp = setup_bot(db)
    listener = create_listener(db, bot)

    logger.info("Starting SignalDeal listener & bot...")
    await register_commands(bot)
    await listener.start()

    try:
        await asyncio.gather(
            dp.start_polling(bot),
            listener.run_until_disconnected(),
        )
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
