from datetime import datetime, timedelta, timezone
import html
import re
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from . import config
from .ai_matcher import evaluate_deal
from .db import Database, format_channel_display, normalize_channel
from .i18n import current_language, format_target_badge, get_bot_commands, t
from .target_price import (
    evaluate_target_price,
    format_price,
    has_invalid_inline_target,
    parse_target_arg,
    parse_wish_input,
)

router = Router()

_pending_edits: dict[int, int] = {}
_DURATION_RE = re.compile(r"^\s*(\d+)\s*(m|min|dk|h|hr|s|sa|d|g)\s*$", re.IGNORECASE)


def parse_duration(raw: str) -> timedelta | None:
    match = _DURATION_RE.match(raw or "")
    if not match:
        return None
    amount = int(match.group(1))
    unit = match.group(2).lower()
    if amount <= 0:
        return None
    if unit in ("m", "min", "dk"):
        return timedelta(minutes=amount)
    if unit in ("h", "hr", "s", "sa"):
        return timedelta(hours=amount)
    if unit in ("d", "g"):
        return timedelta(days=amount)
    return None


def _extract_arg(message: Message) -> str:
    text = (message.text or "").strip()
    parts = text.split(maxsplit=1)
    return parts[1].strip() if len(parts) > 1 else ""


async def register_commands(bot: Bot) -> None:
    await bot.set_my_commands(get_bot_commands())


def _default_currency() -> str:
    if config.settings is not None:
        return config.settings.default_currency
    return "TL"


def setup_bot(db: Database) -> tuple[Bot, Dispatcher]:
    bot = Bot(token=config.settings.bot_token)
    dp = Dispatcher()

    # Restrict all commands & callbacks to the self-hosted owner
    router.message.filter(F.from_user.id == config.settings.allowed_user_id)
    router.callback_query.filter(F.from_user.id == config.settings.allowed_user_id)
    dp["db"] = db
    dp.include_router(router)
    return bot, dp


@router.message(Command("start", "help", "baslat", "yardim"))
async def cmd_start(message: Message) -> None:
    await message.answer(t("welcome"), parse_mode="HTML")


@router.message(Command("add", "ekle"))
async def cmd_add(message: Message, db: Database) -> None:
    raw_query = _extract_arg(message)
    if not raw_query:
        await message.answer(t("usage_add"), parse_mode="HTML")
        return
    parsed = parse_wish_input(raw_query, default_currency=_default_currency())
    wish_id = await db.add_wish(
        parsed.query,
        target_price=parsed.target_price,
        target_currency=parsed.target_currency,
    )
    if parsed.target_price is not None and parsed.target_currency is not None:
        formatted_target = format_price(
            parsed.target_price, parsed.target_currency, lang=current_language()
        )
        await message.answer(
            t(
                "added_wish_with_target",
                wish_id=wish_id,
                query=html.escape(parsed.query),
                target=html.escape(formatted_target),
            ),
            parse_mode="HTML",
        )
    else:
        await message.answer(
            t("added_wish", wish_id=wish_id, query=html.escape(parsed.query)),
            parse_mode="HTML",
        )


@router.message(Command("list", "liste"))
async def cmd_list(message: Message, db: Database) -> None:
    wishes = await db.list_wishes()
    if not wishes:
        await message.answer(t("empty_wishlist"), parse_mode="HTML")
        return

    lang = current_language()
    lines = [t("wishlist_header")]
    for wish in wishes:
        line = f"• <b>#{wish.id}</b> — {html.escape(wish.query)}"
        if wish.target_price is not None:
            curr = wish.target_currency or _default_currency()
            formatted_target = format_price(wish.target_price, curr, lang=lang)
            line += f" (🎯 ≤ {html.escape(formatted_target)})"
        lines.append(line)

    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
    )


@router.message(Command("edit", "duzenle"))
async def cmd_edit(message: Message, db: Database) -> None:
    arg = _extract_arg(message)
    parts = arg.split(maxsplit=1)
    if len(parts) < 2 or not parts[0].isdigit() or not parts[1].strip():
        await message.answer(t("usage_edit"), parse_mode="HTML")
        return
    wish_id = int(parts[0])
    raw_new_text = parts[1].strip()
    parsed = parse_wish_input(raw_new_text, default_currency=_default_currency())
    if parsed.target_price is None and has_invalid_inline_target(raw_new_text):
        await message.answer(
            t("invalid_inline_target_hint", wish_id=wish_id), parse_mode="HTML"
        )
        return
    if parsed.target_price is not None and parsed.target_currency is not None:
        updated = await db.update_wish(
            wish_id,
            parsed.query,
            target_price=parsed.target_price,
            target_currency=parsed.target_currency,
            update_target=True,
        )
    else:
        updated = await db.update_wish(wish_id, parsed.query)
    if not updated:
        await message.answer(t("wish_not_found", wish_id=wish_id), parse_mode="HTML")
        return

    wish = await db.get_wish(wish_id)
    if wish is not None and wish.target_price is not None:
        curr = wish.target_currency or _default_currency()
        formatted_target = format_price(wish.target_price, curr, lang=current_language())
        await message.answer(
            t(
                "updated_wish_with_target",
                wish_id=wish_id,
                query=html.escape(wish.query),
                target=html.escape(formatted_target),
            ),
            parse_mode="HTML",
        )
    else:
        await message.answer(
            t("updated_wish", wish_id=wish_id, query=html.escape(parsed.query)),
            parse_mode="HTML",
        )


@router.message(Command("target", "hedef"))
async def cmd_target(message: Message, db: Database) -> None:
    arg = _extract_arg(message)
    parts = arg.split(maxsplit=1)
    if len(parts) < 2 or not parts[0].isdigit() or not parts[1].strip():
        await message.answer(t("usage_target"), parse_mode="HTML")
        return
    wish_id = int(parts[0])
    parsed = parse_target_arg(parts[1].strip(), default_currency=_default_currency())
    if parsed is None:
        await message.answer(t("usage_target"), parse_mode="HTML")
        return

    if parsed.clear:
        updated = await db.set_wish_target(wish_id, None, None)
        if not updated:
            await message.answer(t("wish_not_found", wish_id=wish_id), parse_mode="HTML")
            return
        await message.answer(t("target_cleared", wish_id=wish_id), parse_mode="HTML")
        return

    updated = await db.set_wish_target(
        wish_id, parsed.target_price, parsed.target_currency
    )
    if not updated:
        await message.answer(t("wish_not_found", wish_id=wish_id), parse_mode="HTML")
        return

    formatted_target = format_price(
        parsed.target_price or 0.0,
        parsed.target_currency or _default_currency(),
        lang=current_language(),
    )
    await message.answer(
        t(
            "target_updated",
            wish_id=wish_id,
            target=html.escape(formatted_target),
        ),
        parse_mode="HTML",
    )


@router.message(Command("cancel", "iptal"))
async def cmd_cancel(message: Message) -> None:
    if message.from_user and message.from_user.id in _pending_edits:
        _pending_edits.pop(message.from_user.id, None)
        await message.answer(t("edit_cancelled"))


@router.message(Command("remove", "sil"))
async def cmd_remove(message: Message, db: Database) -> None:
    arg = _extract_arg(message)
    if not arg.isdigit():
        await message.answer(t("usage_remove"), parse_mode="HTML")
        return
    wish_id = int(arg)
    removed = await db.remove_wish(wish_id)
    key = "removed_wish" if removed else "wish_not_found"
    await message.answer(t(key, wish_id=wish_id), parse_mode="HTML")


@router.callback_query(F.data.startswith("rm_wish:"))
async def cb_remove_wish(callback: CallbackQuery, db: Database) -> None:
    raw_id = (callback.data or "").split(":", 1)[1]
    if not raw_id.isdigit():
        await callback.answer()
        return
    wish_id = int(raw_id)
    removed = await db.remove_wish(wish_id)
    if removed:
        await callback.answer(t("cb_removed", wish_id=wish_id))
        if callback.message:
            await callback.message.answer(
                t("removed_wish", wish_id=wish_id), parse_mode="HTML"
            )
    else:
        await callback.answer(t("cb_already_removed", wish_id=wish_id))


@router.message(Command("addchannel", "kanalekle"))
async def cmd_add_channel(message: Message, db: Database) -> None:
    ch = _extract_arg(message)
    if not ch:
        await message.answer(t("usage_addchannel"), parse_mode="HTML")
        return
    normalized = normalize_channel(ch)
    added = await db.add_channel(normalized)
    if added:
        await message.answer(
            t("added_channel", channel=html.escape(format_channel_display(normalized))),
            parse_mode="HTML",
        )
    else:
        await message.answer(t("channel_exists"))


@router.message(Command("channels", "kanallar"))
async def cmd_channels(message: Message, db: Database) -> None:
    channels = await db.list_channels()
    if not channels:
        await message.answer(t("empty_channels"), parse_mode="HTML")
        return
    lines = [t("channels_header")] + [
        f"• {html.escape(format_channel_display(c))}" for c in channels
    ]
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("removechannel", "kanalsil"))
async def cmd_remove_channel(message: Message, db: Database) -> None:
    ch = _extract_arg(message)
    if not ch:
        await message.answer(t("usage_removechannel"), parse_mode="HTML")
        return
    normalized = normalize_channel(ch)
    removed = await db.remove_channel(normalized)
    if removed:
        await message.answer(
            t("removed_channel", channel=html.escape(format_channel_display(normalized))),
            parse_mode="HTML",
        )
    else:
        await message.answer(t("channel_not_found"))


@router.message(Command("pause", "duraklat"))
async def cmd_pause(message: Message, db: Database) -> None:
    await db.set_paused(True)
    await message.answer(t("paused"), parse_mode="HTML")


@router.message(Command("resume", "devam"))
async def cmd_resume(message: Message, db: Database) -> None:
    await db.set_paused(False)
    await message.answer(t("resumed"))


@router.message(Command("mute", "sustur"))
async def cmd_mute(message: Message, db: Database) -> None:
    arg = _extract_arg(message)
    delta = parse_duration(arg)
    if delta is None:
        await message.answer(t("usage_mute"), parse_mode="HTML")
        return
    until = datetime.now(timezone.utc) + delta
    await db.set_muted_until(until)
    await message.answer(
        t(
            "muted",
            duration=html.escape(arg),
            until=until.strftime("%Y-%m-%d %H:%M"),
        ),
        parse_mode="HTML",
    )


@router.message(Command("history", "gecmis"))
async def cmd_history(message: Message, db: Database) -> None:
    matches = await db.list_recent_matches(limit=10)
    if not matches:
        await message.answer(t("empty_history"))
        return
    lines = [t("history_header")]
    for _, wish_query, channel, link, reason, matched_at in matches:
        ch_disp = html.escape(format_channel_display(channel))
        q_disp = html.escape(wish_query)
        r_disp = html.escape(reason)
        entry = f"• <b>{q_disp}</b> ({ch_disp}) — {matched_at[:16]}"
        if r_disp:
            entry += f"\n  💡 {r_disp}"
        if link:
            entry += f"\n  🔗 <a href='{link}'>Link</a>"
        lines.append(entry)
    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


@router.message(Command("summary", "ozet"))
async def cmd_summary(message: Message, db: Database) -> None:
    missed = await db.pop_missed_deals(limit=20)
    if not missed:
        await message.answer(t("summary_empty"))
        return
    lines = [t("summary_header", count=len(missed))]
    for _, wish_query, channel, link, reason, _ in missed:
        item = t(
            "summary_item",
            query=html.escape(wish_query),
            channel=html.escape(channel),
            reason=html.escape(reason),
        )
        if link:
            item += f" (<a href='{html.escape(link)}'>🔗</a>)"
        lines.append(item)
    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


@router.message(Command("test"))
async def cmd_test(message: Message, db: Database) -> None:
    sample = _extract_arg(message)
    if not sample:
        await message.answer(t("usage_test"), parse_mode="HTML")
        return
    wishes = await db.list_wishes()
    if not wishes:
        await message.answer(t("test_no_wishes"), parse_mode="HTML")
        return

    await message.answer(t("test_checking"))
    result = await evaluate_deal(sample, wishes)
    if not result.matched:
        await message.answer(t("test_not_matched"), parse_mode="HTML")
        return

    matched_wish = next((w for w in wishes if w.id == result.wish_id), None)
    matched_query = matched_wish.query if matched_wish is not None else "Wishlist Match"
    lang = current_language()
    decision = evaluate_target_price(
        target_price=matched_wish.target_price if matched_wish is not None else None,
        target_currency=matched_wish.target_currency if matched_wish is not None else None,
        deal_price=result.price,
        deal_currency=result.currency,
        default_currency=_default_currency(),
    )

    if (
        not decision.should_notify
        and decision.deal_price is not None
        and decision.deal_currency is not None
        and decision.target_price is not None
        and decision.target_currency is not None
    ):
        price_str = format_price(decision.deal_price, decision.deal_currency, lang=lang)
        target_str = format_price(decision.target_price, decision.target_currency, lang=lang)
        await message.answer(
            t(
                "test_filtered_by_target",
                wish_id=result.wish_id or 0,
                query=html.escape(matched_query),
                price=html.escape(price_str),
                target=html.escape(target_str),
                reason=html.escape(result.reason),
            ),
            parse_mode="HTML",
        )
        return

    reply = t(
        "test_matched",
        wish_id=result.wish_id or 0,
        query=html.escape(matched_query),
        reason=html.escape(result.reason),
    )
    badge = format_target_badge(decision, lang=lang)
    if badge:
        reply += f"\n{html.escape(badge)}"
    await message.answer(reply, parse_mode="HTML")


@router.message(F.text & ~F.text.startswith("/"))
async def handle_pending_edit(message: Message, db: Database) -> None:
    if not message.from_user:
        return
    wish_id = _pending_edits.pop(message.from_user.id, None)
    if wish_id is None:
        return
    new_query = (message.text or "").strip()
    if not new_query:
        return
    updated = await db.update_wish(wish_id, new_query)
    if updated:
        await message.answer(
            t("updated_wish", wish_id=wish_id, query=html.escape(new_query)),
            parse_mode="HTML",
        )
    else:
        await message.answer(t("wish_not_found", wish_id=wish_id), parse_mode="HTML")
