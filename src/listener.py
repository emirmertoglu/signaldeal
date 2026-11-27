from pathlib import Path
import hashlib
import html
import logging
import time
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from telethon import TelegramClient, events
from .ai_matcher import evaluate_deal
from .config import settings
from .db import Database, format_channel_display
from .i18n import t

logger = logging.getLogger(__name__)


class DealDeduplicator:
    """Prevents duplicate LLM calls for cross-posted deals across channels."""

    def __init__(self, ttl_seconds: int = 6 * 3600) -> None:
        self.ttl_seconds = ttl_seconds
        self._seen: dict[str, float] = {}

    def _fingerprint(self, text: str) -> str:
        normalized = " ".join(text.lower().split())
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def is_duplicate(self, text: str, now: float | None = None) -> bool:
        ts = now if now is not None else time.monotonic()
        # Evict expired entries lazily
        expired = [k for k, v in self._seen.items() if ts - v >= self.ttl_seconds]
        for k in expired:
            del self._seen[k]

        fp = self._fingerprint(text)
        if fp in self._seen:
            return True
        self._seen[fp] = ts
        return False


def create_listener(db: Database, bot: Bot) -> TelegramClient:
    session_path = str(Path("data") / Path(settings.tg_session_name).name)
    client = TelegramClient(
        session_path,
        settings.tg_api_id,
        settings.tg_api_hash,
    )
    dedup = DealDeduplicator()

    @client.on(events.NewMessage)
    async def on_new_message(event: events.NewMessage.Event) -> None:
        if await db.is_effectively_paused():
            return

        chat = await event.get_chat()
        username = getattr(chat, "username", None)
        chat_id_str = str(event.chat_id) if event.chat_id is not None else ""

        monitored = await db.list_channels()
        matched_channel: str | None = None
        if username and username.lower() in monitored:
            matched_channel = username.lower()
        elif chat_id_str and chat_id_str in monitored:
            matched_channel = chat_id_str

        if not matched_channel:
            return

        text = event.raw_text or ""
        if len(text.strip()) < 10:
            return

        if dedup.is_duplicate(text):
            logger.debug("Skipping duplicate deal message from %s", matched_channel)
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
        msg_link = f"https://t.me/{username}/{event.id}" if username else ""
        channel_disp = format_channel_display(matched_channel)

        await db.record_match(
            wish_query=matched_query,
            channel=matched_channel,
            message_link=msg_link,
            reason=result.reason,
        )

        template_key = "deal_notification" if msg_link else "deal_notification_no_link"
        notification = t(
            template_key,
            query=html.escape(matched_query),
            channel=html.escape(channel_disp),
            reason=html.escape(result.reason),
            snippet=html.escape(text[:800]),
            link=msg_link,
        )

        reply_markup = None
        if result.wish_id is not None:
            reply_markup = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=t("btn_bought_remove"),
                            callback_data=f"rm_wish:{result.wish_id}",
                        )
                    ]
                ]
            )

        await bot.send_message(
            chat_id=settings.allowed_user_id,
            text=notification,
            parse_mode="HTML",
            disable_web_page_preview=True,
            reply_markup=reply_markup,
        )

    return client
