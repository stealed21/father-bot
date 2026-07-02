"""Admin panel — Broadcast to users."""
from __future__ import annotations

import asyncio

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from shared.database import get_all_verified_users, get_paying_users
from shared.states import AdminBroadcastFSM


async def send_broadcast_menu(cb: CallbackQuery, clone_id: int) -> None:
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="📢 All Users", callback_data=f"bc:compose:{clone_id}:all"))
    kb.row(InlineKeyboardButton(text="💳 Paying Users Only", callback_data=f"bc:compose:{clone_id}:paying"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            "<b>📢 Broadcast</b>\n\nChoose recipient group:",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer("<b>📢 Broadcast</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]
    await cb.answer()


def register_broadcast_handlers(router: Router, clone_id: int) -> None:

    @router.callback_query(F.data.startswith(f"bc:compose:{clone_id}:"))
    async def cb_bc_compose(cb: CallbackQuery, state: FSMContext) -> None:
        filter_type = cb.data.split(":")[3]  # type: ignore[union-attr]
        await state.set_state(AdminBroadcastFSM.compose)
        await state.update_data(_bc_clone_id=clone_id, _bc_filter=filter_type)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:broadcast:{clone_id}"))
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"📢 Send your message (text, photo, or video) to <b>{'all' if filter_type == 'all' else 'paying'} users</b>:",
            reply_markup=kb.as_markup(),
        )
        await cb.answer()

    @router.message(StateFilter(AdminBroadcastFSM.compose))
    async def fsm_bc_compose(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_bc_clone_id") != clone_id:
            return
        await state.update_data(bc_msg_id=msg.message_id, bc_chat_id=msg.chat.id)
        await state.set_state(AdminBroadcastFSM.confirm)
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="✅ Send Now", callback_data=f"bc:send:{clone_id}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data=f"rd:broadcast:{clone_id}"),
        )
        filter_type = d.get("_bc_filter", "all")
        if filter_type == "all":
            users = await get_all_verified_users(clone_id)
        else:
            users = await get_paying_users(clone_id)
        await msg.answer(
            f"📢 Preview above. Ready to send to <b>{len(users)} users</b>.",
            reply_markup=kb.as_markup(),
        )

    @router.callback_query(F.data == f"bc:send:{clone_id}", StateFilter(AdminBroadcastFSM.confirm))
    async def cb_bc_send(cb: CallbackQuery, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_bc_clone_id") != clone_id:
            return await cb.answer()
        await state.clear()
        filter_type = d.get("_bc_filter", "all")
        if filter_type == "all":
            users = await get_all_verified_users(clone_id)
        else:
            users = await get_paying_users(clone_id)

        src_chat = d["bc_chat_id"]
        src_msg = d["bc_msg_id"]
        sent, failed = 0, 0
        progress_msg = await cb.message.answer(f"📢 Sending to {len(users)} users…")  # type: ignore[union-attr]

        for i, user in enumerate(users):
            try:
                await cb.bot.forward_message(user["user_id"], src_chat, src_msg)  # type: ignore[union-attr]
                sent += 1
            except Exception:
                failed += 1
            if (i + 1) % 20 == 0:
                try:
                    await progress_msg.edit_text(f"📢 Progress: {i+1}/{len(users)}…")
                except Exception:
                    pass
            await asyncio.sleep(0.05)

        await progress_msg.edit_text(f"✅ Broadcast complete: {sent} sent, {failed} failed.")
        await cb.answer()
