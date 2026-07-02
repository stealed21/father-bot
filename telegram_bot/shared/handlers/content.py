"""Clone bot — re-send content to a user on demand."""
from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from shared.database import get_content, get_user


def make_router(clone_id: int) -> Router:
    router = Router()

    @router.message(Command("content"))
    async def cmd_content(msg: Message) -> None:
        items = await get_content(clone_id)
        if not items:
            await msg.answer("📹 No content available yet.")
            return
        for item in items:
            ft = item["file_type"]
            caption = item.get("caption") or ""
            try:
                if ft == "photo":
                    await msg.answer_photo(item["file_id"], caption=caption)
                elif ft == "video":
                    await msg.answer_video(item["file_id"], caption=caption)
                elif ft == "document":
                    await msg.answer_document(item["file_id"], caption=caption)
            except Exception:
                pass

    return router
