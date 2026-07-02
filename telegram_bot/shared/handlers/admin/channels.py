"""Admin panel — Manage channels (add / remove / conflict resolution)."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from clone_manager import async_stop_clone, reload_clone_channels
from shared.father_db import (
    add_channel_to_clone,
    find_active_channel_owner,
    get_clone,
    get_clone_channels,
    pause_channel,
    remove_channel_from_clone,
)
from shared.states import AddChannel
from shared.utils import utcnow_str


async def send_channels_menu(cb: CallbackQuery, clone_id: int) -> None:
    channels = await get_clone_channels(clone_id)
    clone = await get_clone(clone_id)
    bot_name = clone.get("bot_username", "?") if clone else "?"
    kb = InlineKeyboardBuilder()
    for ch in channels:
        icon = "🟢" if ch["status"] == "active" else "🔴"
        label = f"{icon} {ch.get('channel_name') or ch['channel_id']}"
        kb.row(
            InlineKeyboardButton(text=label, callback_data="noop"),
            InlineKeyboardButton(text="🗑 Remove", callback_data=f"ch:remove:{clone_id}:{ch['id']}"),
        )
    kb.row(InlineKeyboardButton(text="➕ Add Channel", callback_data=f"ch:add:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"<b>📡 Manage Channels — @{bot_name}</b>\n\n"
            f"{len(channels)} channel(s) linked.",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer(  # type: ignore[union-attr]
            f"<b>📡 Manage Channels</b>", reply_markup=kb.as_markup()
        )
    await cb.answer()


def register_channel_handlers(router: Router, clone_id: int) -> None:

    @router.callback_query(F.data.startswith(f"ch:remove:{clone_id}:"))
    async def cb_remove_channel(cb: CallbackQuery) -> None:
        ch_id = int(cb.data.split(":")[3])  # type: ignore[union-attr]
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="✅ Yes, remove", callback_data=f"ch:remove_confirm:{clone_id}:{ch_id}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data=f"rd:channels:{clone_id}"),
        )
        await cb.message.edit_text("⚠️ Remove this channel link?", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.callback_query(F.data.startswith(f"ch:remove_confirm:{clone_id}:"))
    async def cb_remove_confirm(cb: CallbackQuery) -> None:
        ch_row_id = int(cb.data.split(":")[3])  # type: ignore[union-attr]
        await remove_channel_from_clone(ch_row_id)
        clone = await get_clone(clone_id)
        if clone and clone.get("process_id"):
            reload_clone_channels(clone["process_id"])
        await cb.answer("Channel removed")
        await send_channels_menu(cb, clone_id)

    @router.callback_query(F.data == f"ch:add:{clone_id}")
    async def cb_add_channel(cb: CallbackQuery, state: FSMContext) -> None:
        await state.set_state(AddChannel.channel_id)
        await state.update_data(_ch_clone_id=clone_id)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:channels:{clone_id}"))
        await cb.message.edit_text(  # type: ignore[union-attr]
            "📡 Send the channel ID to add\n(e.g. <code>-100123456789</code>)\n\n"
            "Make sure the clone bot is an admin of that channel.",
            reply_markup=kb.as_markup(),
        )
        await cb.answer()

    @router.message(StateFilter(AddChannel.channel_id))
    async def fsm_channel_id(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_ch_clone_id") != clone_id:
            return
        channel_id = (msg.text or "").strip()
        if not channel_id:
            await msg.answer("❌ Please send a valid channel ID.")
            return

        # Conflict check
        existing = await find_active_channel_owner(channel_id)
        if existing and existing["clone_id"] != clone_id:
            await state.update_data(conflict_channel_id=channel_id, conflict_clone=existing)
            await state.set_state(AddChannel.conflict_resolution)
            kb = InlineKeyboardBuilder()
            kb.row(InlineKeyboardButton(text="🔁 Use Different Channel", callback_data=f"ch:add:{clone_id}"))
            kb.row(InlineKeyboardButton(
                text="⏸ Pause Existing & Use This Channel",
                callback_data=f"ch:force_take:{clone_id}"
            ))
            kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:channels:{clone_id}"))
            await msg.answer(
                f"⚠️ <b>Channel Already In Use</b>\n\n"
                f"This channel is already linked to: 🤖 @{existing.get('bot_username', '?')}\n\n"
                "A channel can only be handled by ONE active clone at a time to avoid "
                "duplicate join-request messages and conflicting approvals.",
                reply_markup=kb.as_markup(),
            )
            return

        # No conflict — link immediately
        await state.clear()
        now = utcnow_str()
        await add_channel_to_clone(clone_id, channel_id, channel_id, now)
        clone = await get_clone(clone_id)
        if clone and clone.get("process_id"):
            reload_clone_channels(clone["process_id"])
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="📡 Manage Channels", callback_data=f"rd:channels:{clone_id}"))
        await msg.answer(f"✅ Channel <code>{channel_id}</code> added.", reply_markup=kb.as_markup())

    @router.callback_query(F.data == f"ch:force_take:{clone_id}", StateFilter(AddChannel.conflict_resolution))
    async def cb_force_take(cb: CallbackQuery, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_ch_clone_id") != clone_id:
            return await cb.answer()
        conflict_clone = d.get("conflict_clone", {})
        channel_id = d.get("conflict_channel_id", "")
        await state.clear()

        # Pause the conflicting clone's channel
        if conflict_clone.get("cc_id"):
            await pause_channel(conflict_clone["cc_id"])
        # Stop conflicting clone if it's running
        if conflict_clone.get("process_id"):
            await async_stop_clone(conflict_clone["clone_id"], conflict_clone["process_id"])

        now = utcnow_str()
        await add_channel_to_clone(clone_id, channel_id, channel_id, now)
        clone = await get_clone(clone_id)
        if clone and clone.get("process_id"):
            reload_clone_channels(clone["process_id"])
        await cb.answer("Done")
        await send_channels_menu(cb, clone_id)
