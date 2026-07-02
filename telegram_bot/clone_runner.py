"""
clone_runner.py — Entry point for each clone bot process.

Usage: python clone_runner.py --clone_id=<id>
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import signal
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from pyrogram import Client, filters
from pyrogram.types import ChatJoinRequest

from config import (
    DRIP_INTERVAL_HOURS,
    ABANDONED_CART_MINUTES,
    DEMO_NUDGE_MINUTES,
    DAILY_DIGEST_HOUR,
    SUPER_ADMIN_IDS,
    PYROGRAM_API_ID,
    PYROGRAM_API_HASH,
    PYROGRAM_SESSION,
    FATHER_BOT_TOKEN,
)
from shared.database import (
    get_all_verified_users,
    get_clone_setting,
    get_content,
    get_user,
    has_nudge,
    record_nudge,
    update_last_content_sent,
    upsert_user,
    get_pending_orders,
    count_users,
    total_revenue,
    count_recent_purchases,
)
from shared.father_db import get_clone, get_clone_channels, update_clone_stats
from shared.handlers import storefront, payment, orders, content as content_handler
from shared.locales import t
from shared.utils import generate_referral_code, utcnow_str

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global bot and clone_id accessible to scheduler jobs
_bot: Bot | None = None
_clone_id: int = 0
_monitored_channels: set[str] = set()
_reload_flag = False


def _parse_args() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--clone_id", type=int, required=True)
    args = parser.parse_args()
    return args.clone_id


async def _load_monitored_channels(clone_id: int) -> set[str]:
    channels = await get_clone_channels(clone_id)
    return {c["channel_id"] for c in channels if c.get("status") == "active"}


# ── Drip content delivery ────────────────────────────────────────────────────

async def drip_content_job() -> None:
    global _bot, _clone_id
    if not _bot or not _clone_id:
        return
    content_items = await get_content(_clone_id)
    if not content_items:
        return

    users = await get_all_verified_users(_clone_id)
    sent, failed = 0, 0
    now = utcnow_str()

    for user in users:
        lang = user.get("language", "en")
        for item in content_items:
            try:
                ft = item["file_type"]
                if ft == "photo":
                    await _bot.send_photo(_clone_id, item["file_id"], caption=item.get("caption") or "")
                elif ft == "video":
                    await _bot.send_video(user["user_id"], item["file_id"], caption=item.get("caption") or "")
                elif ft == "document":
                    await _bot.send_document(user["user_id"], item["file_id"], caption=item.get("caption") or "")
                sent += 1
                await asyncio.sleep(0.05)  # avoid flooding
            except Exception:
                failed += 1
        await update_last_content_sent(_clone_id, user["user_id"], now)

    # Send delivery report to father bot
    try:
        clone = await get_clone(_clone_id)
        bot_username = clone.get("bot_username", "?") if clone else "?"
        father_bot = Bot(token=FATHER_BOT_TOKEN)
        for admin_id in SUPER_ADMIN_IDS:
            await father_bot.send_message(
                admin_id,
                f"📬 <b>Drip Report — @{bot_username}</b>\n"
                f"✅ Sent: {sent}  ❌ Failed: {failed}",
            )
        await father_bot.session.close()
    except Exception:
        pass

    # Low-content warning (fewer than 3 items)
    if len(content_items) < 3 and SUPER_ADMIN_IDS:
        try:
            father_bot = Bot(token=FATHER_BOT_TOKEN)
            clone = await get_clone(_clone_id)
            for admin_id in SUPER_ADMIN_IDS:
                await father_bot.send_message(
                    admin_id,
                    f"🔔 <b>Low Content Warning</b> — @{clone.get('bot_username','?')}\n"
                    f"Only {len(content_items)} content item(s) in library!",
                )
            await father_bot.session.close()
        except Exception:
            pass


# ── Abandoned cart nudge ──────────────────────────────────────────────────────

async def abandoned_cart_job() -> None:
    """Nudge users who opened payment but didn't submit screenshot within 30 min."""
    global _bot, _clone_id
    if not _bot or not _clone_id:
        return
    # Check FSM state externally is complex; instead we rely on the payment handler
    # recording a "cart_open" marker. This job just polls the nudge_log check.
    # (Full implementation hooks into the payment FSM via a per-user timestamp.)
    pass  # Implemented inline in payment.py via APScheduler callback


# ── Demo nudge ────────────────────────────────────────────────────────────────

async def demo_nudge_job() -> None:
    """Nudge users who clicked demo but haven't purchased within 10 min."""
    global _bot, _clone_id
    if not _bot or not _clone_id:
        return
    from datetime import datetime, timezone, timedelta
    from shared.database import get_all_verified_users
    users = await get_all_verified_users(_clone_id)
    now = datetime.now(timezone.utc)
    for user in users:
        demo_clicked = user.get("demo_clicked_at")
        if not demo_clicked:
            continue
        try:
            clicked_dt = datetime.fromisoformat(demo_clicked).replace(tzinfo=timezone.utc)
        except Exception:
            continue
        if (now - clicked_dt).total_seconds() < DEMO_NUDGE_MINUTES * 60:
            continue
        if await has_nudge(_clone_id, user["user_id"], "demo"):
            continue
        lang = user.get("language", "en")
        from aiogram.utils.keyboard import InlineKeyboardBuilder
        from aiogram.types import InlineKeyboardButton
        kb = InlineKeyboardBuilder()
        kb.button(text=t("buy_access", lang), callback_data="store:buy")
        try:
            await _bot.send_message(
                user["user_id"],
                t("demo_nudge", lang),
                reply_markup=kb.as_markup(),
            )
            await record_nudge(_clone_id, user["user_id"], "demo", utcnow_str())
        except Exception:
            pass


# ── Daily digest ──────────────────────────────────────────────────────────────

async def daily_digest_job() -> None:
    global _clone_id
    if not _clone_id or not FATHER_BOT_TOKEN or not SUPER_ADMIN_IDS:
        return
    try:
        from shared.database import count_users, total_revenue, count_recent_purchases, get_pending_orders
        clone = await get_clone(_clone_id)
        bot_username = clone.get("bot_username", "?") if clone else "?"
        users = await count_users(_clone_id)
        rev = await total_revenue(_clone_id)
        purchases_24h = await count_recent_purchases(_clone_id, 24)
        pending = await get_pending_orders(_clone_id)
        father_bot = Bot(token=FATHER_BOT_TOKEN)
        for admin_id in SUPER_ADMIN_IDS:
            await father_bot.send_message(
                admin_id,
                f"📈 <b>Daily Digest — @{bot_username}</b>\n\n"
                f"💰 Revenue (24h): ₹{purchases_24h}\n"
                f"👥 Total users: {users}\n"
                f"📦 Total revenue: ₹{rev:.0f}\n"
                f"⏳ Pending orders: {len(pending)}\n\n"
                f"{'⚠️ ' + str(len(pending)) + ' orders need your attention!' if pending else '✅ No pending orders.'}",
            )
        await father_bot.session.close()
    except Exception as e:
        logger.error("Daily digest error: %s", e)


# ── Update clone stats in father.db ──────────────────────────────────────────

async def sync_stats_job() -> None:
    global _clone_id
    if not _clone_id:
        return
    try:
        u = await count_users(_clone_id)
        r = await total_revenue(_clone_id)
        await update_clone_stats(_clone_id, u, r)
    except Exception:
        pass


# ── SIGUSR1: reload channel list without restart ──────────────────────────────

def _handle_sigusr1(signum, frame):
    global _reload_flag
    _reload_flag = True


async def _channel_reload_watcher():
    global _reload_flag, _monitored_channels, _clone_id
    while True:
        if _reload_flag:
            _reload_flag = False
            _monitored_channels = await _load_monitored_channels(_clone_id)
            logger.info("Reloaded channels: %s", _monitored_channels)
        await asyncio.sleep(5)


# ── Pyrogram userbot (join request monitor) ───────────────────────────────────

async def run_pyrogram(clone_id: int, bot: Bot) -> None:
    global _monitored_channels
    if not PYROGRAM_API_ID or not PYROGRAM_API_HASH or not PYROGRAM_SESSION:
        logger.warning("Pyrogram not configured — join-request monitoring disabled.")
        return

    pyro = Client(
        name=f"clone_{clone_id}",
        api_id=PYROGRAM_API_ID,
        api_hash=PYROGRAM_API_HASH,
        session_string=PYROGRAM_SESSION,
    )

    @pyro.on_chat_join_request()
    async def handle_join_request(client, join_request: ChatJoinRequest):
        chat_id = str(join_request.chat.id)
        if chat_id not in _monitored_channels:
            return
        user = join_request.from_user
        # DM the user with a verify prompt
        from aiogram.types import InlineKeyboardButton
        from aiogram.utils.keyboard import InlineKeyboardBuilder
        # We can't know their lang yet — default en
        kb = InlineKeyboardBuilder()
        kb.button(text=t("verify_button", "en"), url=f"https://t.me/{(await bot.get_me()).username}?start=verify_{chat_id}")
        try:
            await bot.send_message(
                user.id,
                t("verify_prompt", "en"),
                reply_markup=kb.as_markup(),
            )
        except Exception:
            pass

    await pyro.start()
    logger.info("Pyrogram userbot started for clone %d", clone_id)
    await asyncio.Event().wait()  # run forever
    await pyro.stop()


# ── aiogram bot handlers ──────────────────────────────────────────────────────

async def setup_aiogram(clone_id: int, token: str) -> tuple[Bot, Dispatcher]:
    global _bot, _clone_id
    _clone_id = clone_id
    bot = Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    _bot = bot
    dp = Dispatcher(storage=MemoryStorage())

    # Register user-facing routers
    dp.include_router(storefront.make_router(clone_id))
    dp.include_router(payment.make_router(clone_id))
    dp.include_router(orders.make_router(clone_id))
    dp.include_router(content_handler.make_router(clone_id))

    return bot, dp


# ── Main ──────────────────────────────────────────────────────────────────────

async def main():
    global _monitored_channels

    clone_id = _parse_args()
    clone = await get_clone(clone_id)
    if not clone:
        logger.error("Clone %d not found in father.db", clone_id)
        sys.exit(1)

    token = clone["bot_token"]
    _monitored_channels = await _load_monitored_channels(clone_id)

    bot, dp = await setup_aiogram(clone_id, token)

    # Signal handler for channel reload
    try:
        signal.signal(signal.SIGUSR1, _handle_sigusr1)
    except (OSError, ValueError):
        pass

    # Scheduler
    scheduler = AsyncIOScheduler()
    scheduler.add_job(drip_content_job, "interval", hours=DRIP_INTERVAL_HOURS)
    scheduler.add_job(demo_nudge_job, "interval", minutes=5)
    scheduler.add_job(sync_stats_job, "interval", minutes=10)
    scheduler.add_job(daily_digest_job, "cron", hour=DAILY_DIGEST_HOUR, minute=0)
    scheduler.start()

    logger.info("Clone %d (@%s) starting", clone_id, clone.get("bot_username", "?"))

    # Run aiogram + pyrogram concurrently
    tasks = [
        asyncio.create_task(dp.start_polling(bot, allowed_updates=["message", "callback_query"])),
        asyncio.create_task(_channel_reload_watcher()),
    ]
    if PYROGRAM_SESSION:
        tasks.append(asyncio.create_task(run_pyrogram(clone_id, bot)))

    try:
        await asyncio.gather(*tasks)
    finally:
        scheduler.shutdown()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
