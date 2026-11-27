from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command
from aiogram.types import BotCommand, Message
from .config import settings
from .db import Database

router = Router()


async def register_commands(bot: Bot) -> None:
    commands = [
        BotCommand(command="start", description="Show help and command list"),
        BotCommand(command="add", description="Add a product to your wishlist"),
        BotCommand(command="list", description="Show your active wishlist"),
        BotCommand(command="remove", description="Remove an item by ID"),
        BotCommand(command="addchannel", description="Monitor a deal channel"),
        BotCommand(command="channels", description="List monitored channels"),
        BotCommand(command="removechannel", description="Stop monitoring a channel"),
        BotCommand(command="pause", description="Pause deal notifications"),
        BotCommand(command="resume", description="Resume deal notifications"),
    ]
    await bot.set_my_commands(commands)


def setup_bot(db: Database) -> tuple[Bot, Dispatcher]:
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()

    # Restrict all commands to the self-hosted owner
    router.message.filter(F.from_user.id == settings.allowed_user_id)
    dp["db"] = db
    dp.include_router(router)
    return bot, dp


@router.message(Command("start", "help"))
async def cmd_start(message: Message) -> None:
    text = (
        "🎯 <b>SignalDeal</b> — Mute the noise, catch only what you need.\n\n"
        "<b>Wishlist Commands:</b>\n"
        "• <code>/add &lt;item&gt;</code> — Add a product (e.g. <code>/add Macbook Pro M5 Pro+</code>)\n"
        "• <code>/list</code> — Show your active wishlist\n"
        "• <code>/remove &lt;id&gt;</code> — Remove an item by ID\n\n"
        "<b>Channel Commands:</b>\n"
        "• <code>/addchannel &lt;@channel&gt;</code> — Monitor a deal channel\n"
        "• <code>/channels</code> — List monitored channels\n"
        "• <code>/removechannel &lt;@channel&gt;</code> — Stop monitoring a channel\n\n"
        "<b>Control:</b>\n"
        "• <code>/pause</code> — Pause deal notifications\n"
        "• <code>/resume</code> — Resume deal notifications"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(Command("add"))
async def cmd_add(message: Message, db: Database) -> None:
    query = (message.text or "").removeprefix("/add").strip()
    if not query:
        await message.answer("Usage: <code>/add Macbook Pro M5 Pro+</code>", parse_mode="HTML")
        return
    wish_id = await db.add_wish(query)
    await message.answer(f"✅ Added <b>#{wish_id}</b>: {query}", parse_mode="HTML")


@router.message(Command("list"))
async def cmd_list(message: Message, db: Database) -> None:
    wishes = await db.list_wishes()
    if not wishes:
        await message.answer("📭 Your wishlist is empty. Use <code>/add &lt;item&gt;</code> to add one.", parse_mode="HTML")
        return
    lines = ["📋 <b>Your Active Wishlist:</b>\n"]
    for wid, query in wishes:
        lines.append(f"• <b>#{wid}</b> — {query}")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("remove"))
async def cmd_remove(message: Message, db: Database) -> None:
    arg = (message.text or "").removeprefix("/remove").strip()
    if not arg.isdigit():
        await message.answer("Usage: <code>/remove &lt;id&gt;</code>", parse_mode="HTML")
        return
    removed = await db.remove_wish(int(arg))
    if removed:
        await message.answer(f"🗑️ Removed <b>#{arg}</b> from wishlist.", parse_mode="HTML")
    else:
        await message.answer(f"⚠️ Item <b>#{arg}</b> not found.", parse_mode="HTML")


@router.message(Command("addchannel"))
async def cmd_add_channel(message: Message, db: Database) -> None:
    ch = (message.text or "").removeprefix("/addchannel").strip()
    if not ch:
        await message.answer("Usage: <code>/addchannel @channelname</code>", parse_mode="HTML")
        return
    added = await db.add_channel(ch)
    if added:
        await message.answer(f"📡 Now monitoring <b>@{ch.lstrip('@').lower()}</b>", parse_mode="HTML")
    else:
        await message.answer("ℹ️ Channel is already in your list.")


@router.message(Command("channels"))
async def cmd_channels(message: Message, db: Database) -> None:
    channels = await db.list_channels()
    if not channels:
        await message.answer("📭 No channels monitored. Use <code>/addchannel @channel</code>.", parse_mode="HTML")
        return
    lines = ["📡 <b>Monitored Channels:</b>\n"] + [f"• @{c}" for c in channels]
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("removechannel"))
async def cmd_remove_channel(message: Message, db: Database) -> None:
    ch = (message.text or "").removeprefix("/removechannel").strip()
    if not ch:
        await message.answer("Usage: <code>/removechannel @channelname</code>", parse_mode="HTML")
        return
    removed = await db.remove_channel(ch)
    if removed:
        await message.answer(f"🔇 Stopped monitoring <b>@{ch.lstrip('@').lower()}</b>", parse_mode="HTML")
    else:
        await message.answer("⚠️ Channel not found in your list.")


@router.message(Command("pause"))
async def cmd_pause(message: Message, db: Database) -> None:
    await db.set_paused(True)
    await message.answer("⏸️ Notifications paused. Use <code>/resume</code> when ready.", parse_mode="HTML")


@router.message(Command("resume"))
async def cmd_resume(message: Message, db: Database) -> None:
    await db.set_paused(False)
    await message.answer("▶️ Notifications resumed!")
