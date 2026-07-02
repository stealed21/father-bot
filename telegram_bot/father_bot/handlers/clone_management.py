"""Father bot — clone creation and My Clones panel."""
from __future__ import annotations

import asyncio

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    Message,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from clone_manager import async_spawn_clone, async_stop_clone, async_restart_clone
from config import SUPER_ADMIN_IDS
from shared.father_db import (
    create_clone,
    get_all_clones,
    get_clone,
    get_default_content,
    get_default_packages,
    get_default_payment_methods,
    get_setting,
    add_channel_to_clone,
)
from shared.database import init_clone_db, seed_clone_from_defaults
from shared.states import CreateClone
from shared.utils import paginate, utcnow_str

router = Router()

PAGE_SIZE = 8


def _is_admin(uid: int) -> bool:
    return uid in SUPER_ADMIN_IDS


# ── My Clones list ────────────────────────────────────────────────────────────

def clones_kb(clones: list[dict], page: int, total_pages: int) -> InlineKeyboardBuilder:
    kb = InlineKeyboardBuilder()
    for c in clones:
        status_icon = "🟢" if c["status"] == "active" else "🔴"
        label = f"{status_icon} @{c.get('bot_username','?')} | 👥{c['total_users']} | ₹{c['total_revenue']:.0f}"
        kb.row(InlineKeyboardButton(text=label, callback_data=f"clone:dash:{c['clone_id']}"))
    # Pagination
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="◀️", callback_data=f"father:clones:{page-1}"))
    nav.append(InlineKeyboardButton(text=f"{page+1}/{total_pages}", callback_data="noop"))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton(text="▶️", callback_data=f"father:clones:{page+1}"))
    if nav:
        kb.row(*nav)
    kb.row(InlineKeyboardButton(text="⬅️ Back", callback_data="father:menu"))
    return kb


@router.callback_query(F.data.startswith("father:clones"))
async def cb_my_clones(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    parts = cb.data.split(":")  # type: ignore[union-attr]
    page = int(parts[2]) if len(parts) > 2 else 0
    all_clones = await get_all_clones()
    page_clones, total_pages, page = paginate(all_clones, page, PAGE_SIZE)
    text = f"<b>🤖 My Clones</b>  ({len(all_clones)} total)\n\nTap a clone to open its dashboard:"
    await cb.message.edit_text(text, reply_markup=clones_kb(page_clones, page, total_pages).as_markup())  # type: ignore[union-attr]
    await cb.answer()


# ── Create New Clone FSM ──────────────────────────────────────────────────────

@router.callback_query(F.data == "father:create_clone")
async def cb_create_clone(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await state.set_state(CreateClone.bot_token)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="❌ Cancel", callback_data="father:create_cancel"))
    await cb.message.edit_text(  # type: ignore[union-attr]
        "➕ <b>Create New Clone</b>\n\n"
        "Step 1/3 — Send me the <b>bot token</b> from @BotFather:",
        reply_markup=kb.as_markup(),
    )
    await cb.answer()


@router.message(StateFilter(CreateClone.bot_token))
async def fsm_got_token(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    token = msg.text.strip() if msg.text else ""  # type: ignore[union-attr]
    if ":" not in token or len(token) < 20:
        await msg.answer("❌ That doesn't look like a valid bot token. Try again:")
        return
    # Quick verify — try fetching bot info
    try:
        tmp_bot = Bot(token=token)
        info = await tmp_bot.get_me()
        await tmp_bot.session.close()
    except Exception:
        await msg.answer("❌ Could not connect with that token. Check it and try again:")
        return
    await state.update_data(bot_token=token, bot_username=info.username or "")
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="❌ Cancel", callback_data="father:create_cancel"))
    await msg.answer(
        f"✅ Token verified — <b>@{info.username}</b>\n\n"
        "Step 2/3 — Enter the <b>owner admin label</b> (a Telegram user ID or name for your records). "
        "This is for labelling only:",
        reply_markup=kb.as_markup(),
    )
    await state.set_state(CreateClone.admin_label)


@router.message(StateFilter(CreateClone.admin_label))
async def fsm_got_admin_label(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    label = msg.text.strip() if msg.text else "N/A"  # type: ignore[union-attr]
    try:
        admin_id = int(label)
    except ValueError:
        admin_id = 0
    await state.update_data(owner_admin_id=admin_id)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⏭ Skip", callback_data="father:create_skip_channels"))
    kb.row(InlineKeyboardButton(text="❌ Cancel", callback_data="father:create_cancel"))
    await msg.answer(
        "Step 3/3 — Send <b>channel IDs</b> to link immediately (one per line, e.g. <code>-100123456789</code>).\n\n"
        "You can skip this and add channels later from the dashboard.",
        reply_markup=kb.as_markup(),
    )
    await state.set_state(CreateClone.channel_ids)


async def _finalize_clone(event: Message | CallbackQuery, state: FSMContext, channel_ids: list[str]) -> None:
    data = await state.get_data()
    await state.clear()

    bot_token: str = data["bot_token"]
    bot_username: str = data.get("bot_username", "")
    owner_admin_id: int = data.get("owner_admin_id", 0)
    now = utcnow_str()

    clone_id = await create_clone(bot_token, bot_username, owner_admin_id, now)

    # Init clone DB and seed defaults
    await init_clone_db(clone_id)
    pkgs = await get_default_packages()
    payments = await get_default_payment_methods()
    content = await get_default_content()
    settings_map = {
        "welcome_message": await get_setting("default_welcome_message") or "",
        "shop_banner": await get_setting("default_shop_banner") or "",
        "demo_link": await get_setting("default_demo_link") or "",
        "proof_channel_link": await get_setting("default_proof_channel_link") or "",
        "support_contact": "",
        "auto_kick_days": "0",
        "referral_reward_type": "discount",
        "referral_reward_value": "10",
    }
    await seed_clone_from_defaults(clone_id, pkgs, payments, content, settings_map)

    # Link channels
    for ch_id in channel_ids:
        ch_id = ch_id.strip()
        if ch_id:
            await add_channel_to_clone(clone_id, ch_id, ch_id, now)

    # Spawn process
    pid = await async_spawn_clone(clone_id)

    text = (
        f"🎉 <b>Clone live: @{bot_username}</b>\n\n"
        f"Clone ID: <code>{clone_id}</code>\n"
        f"PID: <code>{pid}</code>\n"
        f"Channels linked: {len(channel_ids)}\n\n"
        "All father defaults have been copied.\nYou can customise it from the remote dashboard."
    )
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="📊 Open Dashboard", callback_data=f"clone:dash:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Back to Menu", callback_data="father:menu"))

    msg_obj = event if isinstance(event, Message) else event.message  # type: ignore[union-attr]
    await msg_obj.answer(text, reply_markup=kb.as_markup())


@router.message(StateFilter(CreateClone.channel_ids))
async def fsm_got_channels(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    raw = msg.text or ""  # type: ignore[union-attr]
    channel_ids = [l.strip() for l in raw.splitlines() if l.strip()]
    await _finalize_clone(msg, state, channel_ids)


@router.callback_query(F.data == "father:create_skip_channels")
async def cb_skip_channels(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await cb.answer()
    await _finalize_clone(cb, state, [])


@router.callback_query(F.data == "father:create_cancel")
async def cb_create_cancel(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    from father_bot.handlers.main_menu import WELCOME_TEXT, main_menu_kb
    await cb.message.edit_text(WELCOME_TEXT, reply_markup=main_menu_kb().as_markup())  # type: ignore[union-attr]
    await cb.answer("Cancelled")


# ── Quick clone controls from dashboard ───────────────────────────────────────

@router.callback_query(F.data.startswith("clone:stop:"))
async def cb_stop_clone(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    clone = await get_clone(clone_id)
    if not clone:
        return await cb.answer("Clone not found.", show_alert=True)
    await async_stop_clone(clone_id, clone.get("process_id"))
    await cb.answer("⏸ Clone paused.", show_alert=True)
    # Refresh dashboard
    from father_bot.handlers.remote_dashboard import send_clone_dashboard
    await send_clone_dashboard(cb, clone_id)


@router.callback_query(F.data.startswith("clone:restart:"))
async def cb_restart_clone(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    clone = await get_clone(clone_id)
    if not clone:
        return await cb.answer("Clone not found.", show_alert=True)
    await async_restart_clone(clone_id, clone.get("process_id"))
    await cb.answer("🔄 Clone restarted.", show_alert=True)
    from father_bot.handlers.remote_dashboard import send_clone_dashboard
    await send_clone_dashboard(cb, clone_id)
