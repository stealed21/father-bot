"""
Father bot entry point.
Run: python -m father_bot.bot
"""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import FATHER_BOT_TOKEN, SUPER_ADMIN_IDS
from clone_manager import health_check
from shared.father_db import init_father_db
from shared.handlers.admin.router import make_admin_router

from father_bot.handlers import (
    main_menu,
    clone_management,
    order_approval,
    global_stats,
    settings as settings_handler,
    remote_dashboard,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main() -> None:
    if not FATHER_BOT_TOKEN:
        raise RuntimeError("FATHER_BOT_TOKEN is not set in .env")
    if not SUPER_ADMIN_IDS:
        raise RuntimeError("SUPER_ADMIN_IDS is not set in .env")

    await init_father_db()

    bot = Bot(
        token=FATHER_BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # Register routers in priority order
    dp.include_router(main_menu.router)
    dp.include_router(clone_management.router)
    dp.include_router(order_approval.router)
    dp.include_router(global_stats.router)
    dp.include_router(settings_handler.router)
    dp.include_router(remote_dashboard.router)

    # ── Shared admin panel (handles all clone:* dashboard actions) ──────────
    dp.include_router(make_admin_router())

    # Respawn active clones & resolve channel conflicts on startup
    await health_check(father_bot=bot, super_admin_ids=SUPER_ADMIN_IDS)

    logger.info("Father bot starting (admins: %s)", SUPER_ADMIN_IDS)
    await dp.start_polling(bot, allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    asyncio.run(main())
