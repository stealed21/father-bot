"""Father bot — main menu handler."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import SUPER_ADMIN_IDS

router = Router()


def _is_admin(user_id: int) -> bool:
    return user_id in SUPER_ADMIN_IDS


def main_menu_kb() -> InlineKeyboardBuilder:
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="🤖 My Clones", callback_data="father:clones"),
        InlineKeyboardButton(text="➕ Create New Clone", callback_data="father:create_clone"),
    )
    kb.row(
        InlineKeyboardButton(text="📊 Global Stats", callback_data="father:global_stats"),
        InlineKeyboardButton(text="💳 Default Payments", callback_data="father:default_payments"),
    )
    kb.row(
        InlineKeyboardButton(text="⚙️ Settings", callback_data="father:settings"),
    )
    return kb


WELCOME_TEXT = (
    "<b>👨‍💼 Father Bot — Control Tower</b>\n\n"
    "Manage all your selling bot clones from here.\n\n"
    "Choose an option:"
)


@router.message(Command("start"))
async def cmd_start(msg: Message) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        await msg.answer("⛔ Unauthorised.")
        return
    await msg.answer(WELCOME_TEXT, reply_markup=main_menu_kb().as_markup())


@router.callback_query(F.data == "father:menu")
async def cb_main_menu(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer("⛔ Unauthorised.", show_alert=True)
        return
    await cb.message.edit_text(WELCOME_TEXT, reply_markup=main_menu_kb().as_markup())  # type: ignore[union-attr]
    await cb.answer()
