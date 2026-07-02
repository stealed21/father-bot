"""Clone bot — buyer's order history and feedback."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from shared.database import get_user, get_user_orders, save_rating
from shared.locales import t
from shared.utils import fmt_dt

STATUS_ICONS = {"pending": "⏳", "approved": "✅", "rejected": "❌"}


async def show_my_orders(msg: Message, clone_id: int, lang: str) -> None:
    orders = await get_user_orders(clone_id, msg.from_user.id)  # type: ignore[union-attr]
    if not orders:
        await msg.answer("📦 You have no orders yet.")
        return
    lines = [f"<b>📦 My Orders ({len(orders)})</b>\n"]
    for o in orders:
        icon = STATUS_ICONS.get(o["status"], "❓")
        lines.append(
            f"{icon} <b>#{o['order_num']}</b>  ₹{o['amount']:.0f}  {o['method']}\n"
            f"   {fmt_dt(o['created_at'])}"
        )
    await msg.answer("\n".join(lines))


def make_router(clone_id: int) -> Router:
    router = Router()

    @router.callback_query(F.data == "orders:my")
    async def cb_my_orders(cb: CallbackQuery) -> None:
        user_row = await get_user(clone_id, cb.from_user.id)
        lang = user_row.get("language", "en") if user_row else "en"
        await show_my_orders(cb.message, clone_id, lang)  # type: ignore[arg-type]
        await cb.answer()

    @router.callback_query(F.data.startswith("fb:"))
    async def cb_feedback(cb: CallbackQuery) -> None:
        parts = cb.data.split(":")  # type: ignore[union-attr]
        order_id, rating = int(parts[1]), int(parts[2])
        await save_rating(clone_id, order_id, rating)
        stars = "⭐" * rating
        await cb.message.edit_text(f"✅ Thanks for your feedback! {stars}")  # type: ignore[union-attr]
        await cb.answer()

    return router
