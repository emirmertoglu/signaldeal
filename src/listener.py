from pathlib import Path
import logging
from aiogram import Bot
from telethon import TelegramClient, events
from .ai_matcher import evaluate_deal
from .config import settings
from .db import Database

logger = logging.getLogger(__name__)


def create_listener(db: Database, bot: Bot) -> TelegramClient:
    session_path = str(Path("data") / Path(settings.tg_session_name).name)
    client = TelegramClient(
        session_path,
        settings.tg_api_id,
        settings.tg_api_hash,
    )

    @client.on(events.NewMessage)
    async def on_new_message(event: events.NewMessage.Event) -> None:
        if await db.is_paused():
            return

        chat = await event.get_chat()
        username = getattr(chat, "username", None)
        if not username:
            return

        monitored = await db.list_channels()
        if username.lower() not in monitored:
            return

        text = event.raw_text or ""
        if len(text.strip()) < 10:
            return

        wishes = await db.list_wishes()
        if not wishes:
            return

        result = await evaluate_deal(text, wishes)
        if not result.matched:
            return

        matched_query = next(
            (q for wid, q in wishes if wid == result.wish_id), "Wishlist Match"
        )
        msg_link = f"https://t.me/{username}/{event.id}"

        notification = (
            f"🎯 <b>Deal Match Found!</b>\n"
            f"📌 <b>Need:</b> {matched_query}\n"
            f"📡 <b>Channel:</b> @{username}\n"
            f"💡 <b>AI Note:</b> {result.reason}\n\n"
            f"{text[:800]}\n\n"
            f"🔗 <a href='{msg_link}'>Open Message</a>"
        )
        await bot.send_message(
            chat_id=settings.allowed_user_id,
            text=notification,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )

    return client
