"""Father bot — remote dashboard router. Reads/writes clone DBs directly."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import SUPER_ADMIN_IDS
from shared.father_db import get_clone, get_clone_channels

router = Router()


def _is_admin(uid: int) -> bool:
    return uid in SUPER_ADMIN_IDS


def dashboard_kb(clone_id: int) -> InlineKeyboardBuilder:
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="📊 Stats & Orders", callback_data=f"rd:stats:{clone_id}"),
        InlineKeyboardButton(text="📹 Content", callback_data=f"rd:content:{clone_id}"),
    )
    kb.row(
        InlineKeyboardButton(text="💰 Pricing & Menu", callback_data=f"rd:pricing:{clone_id}"),
        InlineKeyboardButton(text="💳 Payments", callback_data=f"rd:payments:{clone_id}"),
    )
    kb.row(
        InlineKeyboardButton(text="📡 Channels", callback_data=f"rd:channels:{clone_id}"),
        InlineKeyboardButton(text="📢 Broadcast", callback_data=f"rd:broadcast:{clone_id}"),
    )
    kb.row(
        InlineKeyboardButton(text="🎟 Coupons", callback_data=f"rd:coupons:{clone_id}"),
        InlineKeyboardButton(text="🧑‍🤝‍🧑 Referrals", callback_data=f"rd:referrals:{clone_id}"),
    )
    kb.row(InlineKeyboardButton(text="⚙️ Bot Settings", callback_data=f"rd:settings:{clone_id}"))
    kb.row(
        InlineKeyboardButton(text="⏸ Stop Clone", callback_data=f"clone:stop:{clone_id}"),
        InlineKeyboardButton(text="🔄 Restart", callback_data=f"clone:restart:{clone_id}"),
    )
    kb.row(InlineKeyboardButton(text="⬅️ My Clones", callback_data="father:clones"))
    return kb


async def send_clone_dashboard(cb: CallbackQuery, clone_id: int) -> None:
    clone = await get_clone(clone_id)
    if not clone:
        await cb.answer("Clone not found.", show_alert=True)
        return
    status_icon = "🟢" if clone["status"] == "active" else "🔴"
    channels = await get_clone_channels(clone_id)
    ch_line = ", ".join(c.get("channel_name") or c["channel_id"] for c in channels) or "none"
    text = (
        f"<b>📊 Dashboard — @{clone.get('bot_username', '?')}</b>\n\n"
        f"Status: {status_icon} {clone['status']}\n"
        f"👥 Users: {clone['total_users']}  |  💰 Revenue: ₹{clone['total_revenue']:.0f}\n"
        f"📡 Channels: {ch_line}\n\n"
        "Choose a section:"
    )
    try:
        await cb.message.edit_text(text, reply_markup=dashboard_kb(clone_id).as_markup())  # type: ignore[union-attr]
    except Exception:
        await cb.message.answer(text, reply_markup=dashboard_kb(clone_id).as_markup())  # type: ignore[union-attr]


@router.callback_query(F.data.startswith("clone:dash:"))
async def cb_clone_dashboard(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    await send_clone_dashboard(cb, clone_id)
    await cb.answer()


# ── Route sub-sections to their respective admin handlers ─────────────────────

@router.callback_query(F.data.startswith("rd:stats:"))
async def rd_stats(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    from shared.handlers.admin.stats import send_stats
    await send_stats(cb, clone_id)


@router.callback_query(F.data.startswith("rd:content:"))
async def rd_content(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    from shared.handlers.admin.content_mgmt import send_content_menu
    await send_content_menu(cb, clone_id)


@router.callback_query(F.data.startswith("rd:pricing:"))
async def rd_pricing(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    from shared.handlers.admin.pricing import send_pricing_menu
    await send_pricing_menu(cb, clone_id)


@router.callback_query(F.data.startswith("rd:payments:"))
async def rd_payments(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    from shared.handlers.admin.payments import send_payments_menu
    await send_payments_menu(cb, clone_id)


@router.callback_query(F.data.startswith("rd:channels:"))
async def rd_channels(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    from shared.handlers.admin.channels import send_channels_menu
    await send_channels_menu(cb, clone_id)


@router.callback_query(F.data.startswith("rd:broadcast:"))
async def rd_broadcast(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    from shared.handlers.admin.broadcast import send_broadcast_menu
    await send_broadcast_menu(cb, clone_id)


@router.callback_query(F.data.startswith("rd:coupons:"))
async def rd_coupons(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    from shared.handlers.admin.coupons import send_coupons_menu
    await send_coupons_menu(cb, clone_id)


@router.callback_query(F.data.startswith("rd:referrals:"))
async def rd_referrals(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    from shared.handlers.admin.referrals import send_referrals_menu
    await send_referrals_menu(cb, clone_id)


@router.callback_query(F.data.startswith("rd:settings:"))
async def rd_settings(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
    clone_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    from shared.handlers.admin.settings import send_settings_menu
    await send_settings_menu(cb, clone_id)
