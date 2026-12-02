from pathlib import Path
import asyncio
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
from .stock_checker import check_stock
from .url_resolver import resolve_first_product_link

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

    async def _notify_all(
        text: str,
        owner_reply_markup: InlineKeyboardMarkup | None = None,
    ) -> None:
        for chat_id in settings.notify_user_ids:
            markup = owner_reply_markup if chat_id == settings.allowed_user_id else None
            try:
                await bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                    reply_markup=markup,
                )
            except Exception as exc:
                logger.warning("Failed to send notification to %s: %s", chat_id, exc)

    @client.on(events.NewMessage)
    async def on_new_message(event: events.NewMessage.Event) -> None:
        is_paused = await db.is_effectively_paused()
        is_muted = await db.is_muted_only() if is_paused else False
        if is_paused and not is_muted:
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

        if is_muted:
            await db.record_missed_deal(
                wish_query=matched_query,
                channel=channel_disp,
                message_link=msg_link,
                reason=result.reason,
                snippet=text[:300],
            )
            return

        await db.record_match(
            wish_query=matched_query,
            channel=matched_channel,
            message_link=msg_link,
            reason=result.reason,
        )

        # 1) Resolve short links & check stock
        entity_urls = [
            url
            for ent in (getattr(event.message, "entities", None) or [])
            if (url := getattr(ent, "url", None))
        ]
        resolved = await resolve_first_product_link(text, extra_urls=entity_urls)
        extra_badges: list[str] = []
        if resolved is not None:
            stock = await check_stock(resolved.clean_url)
            if stock == "in_stock":
                extra_badges.append(t("stock_in"))
            elif stock == "out_of_stock":
                extra_badges.append(t("stock_out"))

        # 2) Price history comparison
        if result.price is not None and result.wish_id is not None:
            stats = await db.get_price_stats(result.wish_id, result.currency)
            min_180d = stats.get("min_180d")
            min_30d = stats.get("min_30d")
            last_p = stats.get("last_price")
            if min_180d is not None and result.price < min_180d:
                extra_badges.append(t("price_180d_low"))
            elif min_30d is not None and result.price < min_30d:
                extra_badges.append(t("price_30d_low"))
            elif last_p is not None and result.price < last_p:
                pct = int(round(((last_p - result.price) / last_p) * 100))
                if pct >= 3:
                    extra_badges.append(t("price_drop_pct", pct=pct))
            await db.record_price(
                wish_id=result.wish_id,
                price=result.price,
                currency=result.currency,
                channel=matched_channel,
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
        if extra_badges:
            notification += "\n" + " | ".join(extra_badges)
        if resolved is not None and resolved.clean_url != resolved.original_url:
            notification += f"\n🛒 <a href='{html.escape(resolved.clean_url)}'>Ürün Linki</a>"

        is_urgent = any(tag in matched_query.lower() for tag in ("!acil", "!urgent"))
        if is_urgent:
            notification = t("urgent_prefix") + notification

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

        await _notify_all(notification, owner_reply_markup=reply_markup)
        if is_urgent:
            async def _repeat_urgent() -> None:
                await asyncio.sleep(10)
                await _notify_all(notification, owner_reply_markup=reply_markup)
            asyncio.create_task(_repeat_urgent())

    async def _missed_summary_loop() -> None:
        while True:
            await asyncio.sleep(60)
            try:
                if await db.is_muted_only():
                    continue
                missed = await db.pop_missed_deals(limit=20)
                if not missed:
                    continue
                lines = [t("summary_header", count=len(missed))]
                for _, query, ch, link, reason, _ in missed:
                    item = t(
                        "summary_item",
                        query=html.escape(query),
                        channel=html.escape(ch),
                        reason=html.escape(reason),
                    )
                    if link:
                        item += f" (<a href='{html.escape(link)}'>🔗</a>)"
                    lines.append(item)
                await _notify_all("\n".join(lines))
            except Exception as exc:
                logger.debug("Missed summary loop error: %s", exc)

    try:
        asyncio.get_running_loop().create_task(_missed_summary_loop())
    except RuntimeError:
        logger.debug("No running event loop; missed summary loop not started.")

    return client
