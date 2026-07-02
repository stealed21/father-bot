"""
Shared admin router — registers ALL clone-specific admin handlers
with dynamic clone_id extraction from callback_data.

Include this router in the father bot (for remote dashboard access)
and optionally in clone bots.

All callback_data patterns embed clone_id so a single router handles
any number of clones without re-registration at runtime.

Auth: all handlers call _is_admin(); unauthorised users get a silent deny.
"""
from __future__ import annotations

import asyncio

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import SUPER_ADMIN_IDS
from shared.database import (
    add_content,
    add_package,
    add_payment_method,
    count_content,
    delete_content,
    delete_package,
    delete_payment_method,
    get_all_verified_users,
    get_content,
    get_package,
    get_packages,
    get_paying_users,
    get_payment_methods,
    get_referral_leaderboard,
    get_clone_setting,
    get_all_clone_settings,
    get_coupon,
    get_all_coupons,
    move_package,
    set_clone_setting,
    toggle_coupon,
    toggle_payment_method,
    update_package,
    add_coupon,
    add_referral,
)
from shared.states import (
    AdminBroadcastFSM,
    AdminContentFSM,
    AdminCouponFSM,
    AdminPaymentFSM,
    AdminPricingFSM,
    AdminReferralFSM,
    AdminSettingsFSM,
)
from shared.utils import (
    discount_line,
    fmt_dt,
    is_valid_tme_link,
    random_coupon_code,
    utcnow_str,
)


def _is_admin(uid: int) -> bool:
    return uid in SUPER_ADMIN_IDS


def _cid(cb: CallbackQuery, segment: int = 2) -> int:
    """Extract clone_id from callback_data at the given colon-segment index."""
    return int(cb.data.split(":")[segment])  # type: ignore[union-attr]


# ── Pricing & Menu ────────────────────────────────────────────────────────────

async def _send_pricing_menu(cb: CallbackQuery, clone_id: int) -> None:
    pkgs = await get_packages(clone_id)
    kb = InlineKeyboardBuilder()
    for p in pkgs:
        label = f"{'🔗' if p.get('inherited') else '✏️'} {p['name']} — ₹{p['price']:.0f}"
        kb.row(
            InlineKeyboardButton(text=label, callback_data=f"price:edit:{clone_id}:{p['id']}"),
            InlineKeyboardButton(text="⬆️", callback_data=f"price:up:{clone_id}:{p['id']}"),
            InlineKeyboardButton(text="⬇️", callback_data=f"price:down:{clone_id}:{p['id']}"),
            InlineKeyboardButton(text="🗑", callback_data=f"price:del:{clone_id}:{p['id']}"),
        )
    kb.row(InlineKeyboardButton(text="➕ Add Package", callback_data=f"price:add:{clone_id}"))
    kb.row(InlineKeyboardButton(text="👁 Preview", callback_data=f"price:preview:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"<b>💰 Pricing & Menu</b>  ({len(pkgs)} packages)\n🔗 Inherited  ✏️ Custom",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer(f"<b>💰 Pricing & Menu</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]


# re-exported for remote_dashboard usage
async def send_pricing_menu(cb: CallbackQuery, clone_id: int) -> None:
    await _send_pricing_menu(cb, clone_id)


# ── Payment methods ───────────────────────────────────────────────────────────

async def _send_payments_menu(cb: CallbackQuery, clone_id: int) -> None:
    methods = await get_payment_methods(clone_id)
    kb = InlineKeyboardBuilder()
    for m in methods:
        icon = "🟢" if m["enabled"] else "🔴"
        inh = "🔗" if m.get("inherited") else "✏️"
        kb.row(
            InlineKeyboardButton(
                text=f"{icon} {inh} {m['method_name']}",
                callback_data=f"pm:toggle:{clone_id}:{m['id']}:{1 - m['enabled']}"
            ),
            InlineKeyboardButton(text="🗑", callback_data=f"pm:del:{clone_id}:{m['id']}"),
        )
    kb.row(InlineKeyboardButton(text="➕ Add Method", callback_data=f"pm:add:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            "<b>💳 Payment Methods</b>\n🔗 Inherited  ✏️ Custom  |  Tap to toggle",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer("<b>💳 Payment Methods</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]


async def send_payments_menu(cb: CallbackQuery, clone_id: int) -> None:
    await _send_payments_menu(cb, clone_id)


# ── Content management ────────────────────────────────────────────────────────

async def _send_content_menu(cb: CallbackQuery, clone_id: int) -> None:
    items = await get_content(clone_id)
    kb = InlineKeyboardBuilder()
    for i, item in enumerate(items):
        inh = "🔗" if item.get("inherited") else "✏️"
        label = f"#{i+1} {inh} {item['file_type']} — {(item.get('caption') or 'no caption')[:25]}"
        kb.row(
            InlineKeyboardButton(text=label, callback_data="noop"),
            InlineKeyboardButton(text="👁", callback_data=f"cm:preview:{clone_id}:{item['id']}"),
            InlineKeyboardButton(text="🗑", callback_data=f"cm:del:{clone_id}:{item['id']}"),
        )
    kb.row(InlineKeyboardButton(text="➕ Add Content", callback_data=f"cm:add:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"<b>📹 Content Library</b>  ({len(items)} items)\n🔗 Inherited  ✏️ Custom",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer("<b>📹 Content Library</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]


async def send_content_menu(cb: CallbackQuery, clone_id: int) -> None:
    await _send_content_menu(cb, clone_id)


# ── Channels ──────────────────────────────────────────────────────────────────

async def _send_channels_menu(cb: CallbackQuery, clone_id: int) -> None:
    from shared.father_db import get_clone, get_clone_channels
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
            f"<b>📡 Manage Channels — @{bot_name}</b>\n{len(channels)} channel(s) linked.",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer(f"<b>📡 Manage Channels</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]


async def send_channels_menu(cb: CallbackQuery, clone_id: int) -> None:
    await _send_channels_menu(cb, clone_id)


# ── Broadcast ─────────────────────────────────────────────────────────────────

async def _send_broadcast_menu(cb: CallbackQuery, clone_id: int) -> None:
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="📢 All Users", callback_data=f"bc:compose:{clone_id}:all"))
    kb.row(InlineKeyboardButton(text="💳 Paying Users Only", callback_data=f"bc:compose:{clone_id}:paying"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            "<b>📢 Broadcast</b>\n\nChoose recipient group:", reply_markup=kb.as_markup()
        )
    except Exception:
        await cb.message.answer("<b>📢 Broadcast</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]


async def send_broadcast_menu(cb: CallbackQuery, clone_id: int) -> None:
    await _send_broadcast_menu(cb, clone_id)


# ── Coupons ───────────────────────────────────────────────────────────────────

async def _send_coupons_menu(cb: CallbackQuery, clone_id: int) -> None:
    coupons = await get_all_coupons(clone_id)
    kb = InlineKeyboardBuilder()
    for c in coupons:
        icon = "🟢" if c["is_active"] else "🔴"
        label = f"{icon} {c['code']} — {c['discount_type']} {c['discount_value']}"
        kb.row(
            InlineKeyboardButton(text=label, callback_data="noop"),
            InlineKeyboardButton(
                text="⏸" if c["is_active"] else "▶️",
                callback_data=f"cp:toggle:{clone_id}:{c['id']}:{0 if c['is_active'] else 1}"
            ),
        )
    kb.row(InlineKeyboardButton(text="➕ Create Coupon", callback_data=f"cp:add:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"<b>🎟 Coupons</b>  ({len(coupons)} total)", reply_markup=kb.as_markup()
        )
    except Exception:
        await cb.message.answer("<b>🎟 Coupons</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]


async def send_coupons_menu(cb: CallbackQuery, clone_id: int) -> None:
    await _send_coupons_menu(cb, clone_id)


# ── Referrals ─────────────────────────────────────────────────────────────────

async def _send_referrals_menu(cb: CallbackQuery, clone_id: int) -> None:
    reward_type = await get_clone_setting(clone_id, "referral_reward_type", "discount")
    reward_val = await get_clone_setting(clone_id, "referral_reward_value", "10")
    leaderboard = await get_referral_leaderboard(clone_id, limit=5)
    lb_lines = []
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
    for i, row in enumerate(leaderboard):
        uname = f"@{row['username']}" if row.get("username") else str(row["referrer_id"])
        lb_lines.append(f"{medals[i]} {uname} — {row['refs']} refs")
    reward_display = f"{reward_val}% discount" if reward_type == "discount" else f"₹{reward_val} free"
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="✏️ Change Reward", callback_data=f"ref:set_reward:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"<b>🧑‍🤝‍🧑 Referrals</b>\n\nReward: <b>{reward_display}</b>\n\n"
            + ("\n".join(lb_lines) or "No referrals yet."),
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer("<b>🧑‍🤝‍🧑 Referrals</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]


async def send_referrals_menu(cb: CallbackQuery, clone_id: int) -> None:
    await _send_referrals_menu(cb, clone_id)


# ── Settings ──────────────────────────────────────────────────────────────────

async def _send_settings_menu(cb: CallbackQuery, clone_id: int) -> None:
    demo = await get_clone_setting(clone_id, "demo_link", "—")
    proof = await get_clone_setting(clone_id, "proof_channel_link", "—")
    support = await get_clone_setting(clone_id, "support_contact", "—")
    auto_kick = await get_clone_setting(clone_id, "auto_kick_days", "0")
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="✉️ Welcome Message", callback_data=f"bs:welcome:{clone_id}"))
    kb.row(InlineKeyboardButton(text="🖼 Shop Banner", callback_data=f"bs:banner:{clone_id}"))
    kb.row(
        InlineKeyboardButton(text="🔗 Demo Link", callback_data=f"bs:demo:{clone_id}"),
        InlineKeyboardButton(text="📸 Proof Channel", callback_data=f"bs:proof:{clone_id}"),
    )
    kb.row(InlineKeyboardButton(text="📞 Support Contact", callback_data=f"bs:support:{clone_id}"))
    kb.row(InlineKeyboardButton(
        text=f"⏰ Auto-kick: {'OFF' if auto_kick == '0' else auto_kick + 'd'}",
        callback_data=f"bs:autokick:{clone_id}"
    ))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"<b>⚙️ Bot Settings</b>\n\n🔗 Demo: {demo}\n📸 Proof: {proof}\n📞 Support: {support}",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer("<b>⚙️ Bot Settings</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]


async def send_settings_menu(cb: CallbackQuery, clone_id: int) -> None:
    await _send_settings_menu(cb, clone_id)


# ═══════════════════════════════════════════════════════════════════════════════
# Router factory — call once, includes ALL admin handlers
# ═══════════════════════════════════════════════════════════════════════════════

def make_admin_router() -> Router:
    """Return a router with all clone admin handlers (dynamic clone_id from callback data)."""
    router = Router()

    # ── noop ──────────────────────────────────────────────────────────────────
    @router.callback_query(F.data == "noop")
    async def cb_noop(cb: CallbackQuery) -> None:
        await cb.answer()

    # ═══════════════ PRICING ═══════════════════════════════════════════════════

    @router.callback_query(F.data.startswith("price:up:"))
    async def cb_pkg_up(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, pkg_id = int(parts[2]), int(parts[3])
        await move_package(clone_id, pkg_id, -1)
        await cb.answer("Moved up")
        await _send_pricing_menu(cb, clone_id)

    @router.callback_query(F.data.startswith("price:down:"))
    async def cb_pkg_down(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, pkg_id = int(parts[2]), int(parts[3])
        await move_package(clone_id, pkg_id, 1)
        await cb.answer("Moved down")
        await _send_pricing_menu(cb, clone_id)

    @router.callback_query(F.data.startswith("price:del:") & ~F.data.contains("confirm"))
    async def cb_pkg_del(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, pkg_id = int(parts[2]), int(parts[3])
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="✅ Yes, delete", callback_data=f"price:del_confirm:{clone_id}:{pkg_id}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data=f"rd:pricing:{clone_id}"),
        )
        await cb.message.edit_text("⚠️ Delete this package?", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.callback_query(F.data.startswith("price:del_confirm:"))
    async def cb_pkg_del_confirm(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, pkg_id = int(parts[2]), int(parts[3])
        await delete_package(clone_id, pkg_id)
        await cb.answer("Deleted")
        await _send_pricing_menu(cb, clone_id)

    @router.callback_query(F.data.startswith("price:preview:"))
    async def cb_pkg_preview(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        pkgs = await get_packages(clone_id)
        lines = ["<b>👁 Buyer Preview:</b>\n"]
        for p in pkgs:
            disc = p.get("discount_percent", 0)
            label = f"📦 {p['name']} — ₹{p['price']:.0f}"
            if disc:
                label += f"  🔥{disc:.0f}% OFF"
            lines.append(label)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⬅️ Back", callback_data=f"rd:pricing:{clone_id}"))
        await cb.message.edit_text("\n".join(lines), reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.callback_query(F.data.startswith("price:add:"))
    async def cb_pkg_add(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        await state.set_state(AdminPricingFSM.add_name)
        await state.update_data(admin_clone_id=clone_id)
        await cb.message.edit_text("📦 Enter package name:")  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminPricingFSM.add_name))
    async def fsm_pkg_name(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        await state.update_data(pkg_name=msg.text)
        await state.set_state(AdminPricingFSM.add_description)
        await msg.answer("📦 Description:")

    @router.message(StateFilter(AdminPricingFSM.add_description))
    async def fsm_pkg_desc(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        await state.update_data(pkg_desc=msg.text)
        await state.set_state(AdminPricingFSM.add_price)
        await msg.answer("📦 Price (₹):")

    @router.message(StateFilter(AdminPricingFSM.add_price))
    async def fsm_pkg_price(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        try:
            price = float(msg.text or "0")
        except ValueError:
            await msg.answer("❌ Enter a valid number:"); return
        await state.update_data(pkg_price=price)
        await state.set_state(AdminPricingFSM.add_discount)
        await msg.answer("📦 Discount % (0 for none):")

    @router.message(StateFilter(AdminPricingFSM.add_discount))
    async def fsm_pkg_disc(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        try:
            disc = float(msg.text or "0")
        except ValueError:
            disc = 0.0
        await state.update_data(pkg_disc=disc)
        await state.set_state(AdminPricingFSM.add_duration)
        await msg.answer("📦 Validity (days):")

    @router.message(StateFilter(AdminPricingFSM.add_duration))
    async def fsm_pkg_dur(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        try:
            dur = int(msg.text or "30")
        except ValueError:
            dur = 30
        await state.update_data(pkg_dur=dur)
        await state.set_state(AdminPricingFSM.add_delivery)
        await msg.answer("📦 Auto-delivery message:")

    @router.message(StateFilter(AdminPricingFSM.add_delivery))
    async def fsm_pkg_delivery(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        pkgs = await get_packages(clone_id)
        await add_package(clone_id, d["pkg_name"], d["pkg_desc"], d["pkg_price"],
                          d["pkg_disc"], d["pkg_dur"], msg.text or "", len(pkgs), inherited=0)
        await state.clear()
        await msg.answer("✅ Package added!")

    # ═══════════════ PAYMENT METHODS ══════════════════════════════════════════

    @router.callback_query(F.data.startswith("pm:toggle:"))
    async def cb_pm_toggle(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, mid, enabled = int(parts[2]), int(parts[3]), bool(int(parts[4]))
        await toggle_payment_method(clone_id, mid, enabled)
        await cb.answer("Updated")
        await _send_payments_menu(cb, clone_id)

    @router.callback_query(F.data.startswith("pm:del:") & ~F.data.contains("confirm"))
    async def cb_pm_del(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, mid = int(parts[2]), int(parts[3])
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="✅ Yes", callback_data=f"pm:del_confirm:{clone_id}:{mid}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data=f"rd:payments:{clone_id}"),
        )
        await cb.message.edit_text("⚠️ Delete this payment method?", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.callback_query(F.data.startswith("pm:del_confirm:"))
    async def cb_pm_del_confirm(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, mid = int(parts[2]), int(parts[3])
        await delete_payment_method(clone_id, mid)
        await cb.answer("Deleted")
        await _send_payments_menu(cb, clone_id)

    @router.callback_query(F.data.startswith("pm:add:"))
    async def cb_pm_add(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        await state.set_state(AdminPaymentFSM.add_name)
        await state.update_data(admin_clone_id=clone_id)
        await cb.message.edit_text("💳 Enter method name:")  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminPaymentFSM.add_name))
    async def fsm_pm_name(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        await state.update_data(pm_name=msg.text)
        await state.set_state(AdminPaymentFSM.add_details)
        await msg.answer("💳 Enter payment details (UPI ID, wallet, account info):")

    @router.message(StateFilter(AdminPaymentFSM.add_details))
    async def fsm_pm_details(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        await state.update_data(pm_details=msg.text)
        await state.set_state(AdminPaymentFSM.add_qr)
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⏭ Skip QR", callback_data=f"pm:skip_qr:{clone_id}"))
        await msg.answer("💳 Send QR image (or skip):", reply_markup=kb.as_markup())

    @router.callback_query(F.data.startswith("pm:skip_qr:"))
    async def cb_pm_skip_qr(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", _cid(cb, 2))
        await state.clear()
        await add_payment_method(clone_id, d["pm_name"], d["pm_details"], None, inherited=0)
        await cb.answer("✅ Added")
        await _send_payments_menu(cb, clone_id)

    @router.message(StateFilter(AdminPaymentFSM.add_qr))
    async def fsm_pm_qr(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        qr = msg.photo[-1].file_id if msg.photo else None
        await state.clear()
        await add_payment_method(clone_id, d["pm_name"], d["pm_details"], qr, inherited=0)
        await msg.answer("✅ Payment method added.")

    # ═══════════════ CONTENT MANAGEMENT ═══════════════════════════════════════

    @router.callback_query(F.data.startswith("cm:del:"))
    async def cb_cm_del(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, cid = int(parts[2]), int(parts[3])
        await delete_content(clone_id, cid)
        await cb.answer("Deleted")
        await _send_content_menu(cb, clone_id)

    @router.callback_query(F.data.startswith("cm:preview:"))
    async def cb_cm_preview(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, cid = int(parts[2]), int(parts[3])
        items = await get_content(clone_id)
        item = next((i for i in items if i["id"] == cid), None)
        if not item:
            return await cb.answer("Not found.", show_alert=True)
        ft = item["file_type"]
        caption = item.get("caption") or ""
        try:
            if ft == "photo":
                await cb.message.answer_photo(item["file_id"], caption=caption)  # type: ignore[union-attr]
            elif ft == "video":
                await cb.message.answer_video(item["file_id"], caption=caption)  # type: ignore[union-attr]
            elif ft == "document":
                await cb.message.answer_document(item["file_id"], caption=caption)  # type: ignore[union-attr]
        except Exception:
            await cb.answer("Preview error.", show_alert=True)
            return
        await cb.answer()

    @router.callback_query(F.data.startswith("cm:add:"))
    async def cb_cm_add(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        await state.set_state(AdminContentFSM.add_item)
        await state.update_data(admin_clone_id=clone_id)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:content:{clone_id}"))
        await cb.message.edit_text("📹 Send a photo, video, or document:", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminContentFSM.add_item))
    async def fsm_cm_item(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        file_id, file_type = None, None
        if msg.photo:
            file_id, file_type = msg.photo[-1].file_id, "photo"
        elif msg.video:
            file_id, file_type = msg.video.file_id, "video"
        elif msg.document:
            file_id, file_type = msg.document.file_id, "document"
        if not file_id:
            await msg.answer("❌ Send a photo, video, or document."); return
        await state.update_data(cm_file_id=file_id, cm_file_type=file_type)
        await state.set_state(AdminContentFSM.add_caption)
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⏭ Skip caption", callback_data=f"cm:skip_cap:{clone_id}"))
        await msg.answer("📝 Add a caption (or skip):", reply_markup=kb.as_markup())

    @router.message(StateFilter(AdminContentFSM.add_caption))
    async def fsm_cm_caption(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        cnt = await count_content(clone_id)
        await add_content(clone_id, d["cm_file_id"], d["cm_file_type"], msg.text or "", cnt, utcnow_str(), 0)
        await state.clear()
        await msg.answer("✅ Content added.")

    @router.callback_query(F.data.startswith("cm:skip_cap:"), StateFilter(AdminContentFSM.add_caption))
    async def cb_cm_skip_cap(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", _cid(cb, 2))
        cnt = await count_content(clone_id)
        await add_content(clone_id, d["cm_file_id"], d["cm_file_type"], "", cnt, utcnow_str(), 0)
        await state.clear()
        await cb.answer("✅ Added")
        await _send_content_menu(cb, clone_id)

    # ═══════════════ CHANNELS ══════════════════════════════════════════════════

    @router.callback_query(F.data.startswith("ch:remove:") & ~F.data.contains("confirm"))
    async def cb_ch_remove(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, ch_id = int(parts[2]), int(parts[3])
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="✅ Yes", callback_data=f"ch:remove_confirm:{clone_id}:{ch_id}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data=f"rd:channels:{clone_id}"),
        )
        await cb.message.edit_text("⚠️ Remove this channel link?", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.callback_query(F.data.startswith("ch:remove_confirm:"))
    async def cb_ch_remove_confirm(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        from shared.father_db import remove_channel_from_clone, get_clone
        from clone_manager import reload_clone_channels
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, ch_row_id = int(parts[2]), int(parts[3])
        await remove_channel_from_clone(ch_row_id)
        clone = await get_clone(clone_id)
        if clone and clone.get("process_id"):
            reload_clone_channels(clone["process_id"])
        await cb.answer("Removed")
        await _send_channels_menu(cb, clone_id)

    @router.callback_query(F.data.startswith("ch:add:") & ~F.data.startswith("ch:add_ch"))
    async def cb_ch_add(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        from shared.states import AddChannel
        clone_id = _cid(cb, 2)
        await state.set_state(AddChannel.channel_id)
        await state.update_data(admin_clone_id=clone_id)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:channels:{clone_id}"))
        await cb.message.edit_text(  # type: ignore[union-attr]
            "📡 Send the channel ID to add\n(e.g. <code>-100123456789</code>)\n\n"
            "Make sure the clone bot is admin of that channel.",
            reply_markup=kb.as_markup(),
        )
        await cb.answer()

    @router.message(StateFilter("AddChannel:channel_id"))
    async def fsm_ch_id(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        from shared.states import AddChannel
        from shared.father_db import find_active_channel_owner, add_channel_to_clone, get_clone
        from clone_manager import reload_clone_channels
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        channel_id = (msg.text or "").strip()
        if not channel_id:
            await msg.answer("❌ Please send a valid channel ID."); return

        existing = await find_active_channel_owner(channel_id)
        if existing and existing["clone_id"] != clone_id:
            await state.update_data(conflict_channel_id=channel_id, conflict_clone=dict(existing))
            await state.set_state(AddChannel.conflict_resolution)
            kb = InlineKeyboardBuilder()
            kb.row(InlineKeyboardButton(text="🔁 Different Channel", callback_data=f"ch:add:{clone_id}"))
            kb.row(InlineKeyboardButton(text="⏸ Pause Existing & Use This", callback_data=f"ch:force_take:{clone_id}"))
            kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:channels:{clone_id}"))
            await msg.answer(
                f"⚠️ <b>Channel Already In Use</b>\n\n"
                f"Linked to: 🤖 @{existing.get('bot_username', '?')}\n\n"
                "A channel can only belong to ONE active clone at a time.",
                reply_markup=kb.as_markup(),
            )
            return

        await state.clear()
        await add_channel_to_clone(clone_id, channel_id, channel_id, utcnow_str())
        clone = await get_clone(clone_id)
        if clone and clone.get("process_id"):
            reload_clone_channels(clone["process_id"])
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="📡 Channels", callback_data=f"rd:channels:{clone_id}"))
        await msg.answer(f"✅ Channel <code>{channel_id}</code> added.", reply_markup=kb.as_markup())

    @router.callback_query(F.data.startswith("ch:force_take:"))
    async def cb_ch_force_take(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        from shared.states import AddChannel
        from shared.father_db import pause_channel, add_channel_to_clone, get_clone
        from clone_manager import async_stop_clone, reload_clone_channels
        clone_id = _cid(cb, 2)
        d = await state.get_data()
        conflict_clone = d.get("conflict_clone", {})
        channel_id = d.get("conflict_channel_id", "")
        await state.clear()
        if conflict_clone.get("cc_id"):
            await pause_channel(conflict_clone["cc_id"])
        if conflict_clone.get("process_id"):
            await async_stop_clone(conflict_clone["clone_id"], conflict_clone["process_id"])
        await add_channel_to_clone(clone_id, channel_id, channel_id, utcnow_str())
        clone = await get_clone(clone_id)
        if clone and clone.get("process_id"):
            reload_clone_channels(clone["process_id"])
        await cb.answer("Done")
        await _send_channels_menu(cb, clone_id)

    # ═══════════════ BROADCAST ══════════════════════════════════════════════════

    @router.callback_query(F.data.startswith("bc:compose:"))
    async def cb_bc_compose(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, filter_type = int(parts[2]), parts[3]
        await state.set_state(AdminBroadcastFSM.compose)
        await state.update_data(admin_clone_id=clone_id, bc_filter=filter_type)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:broadcast:{clone_id}"))
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"📢 Send message to <b>{'all' if filter_type == 'all' else 'paying'} users</b>:",
            reply_markup=kb.as_markup(),
        )
        await cb.answer()

    @router.message(StateFilter(AdminBroadcastFSM.compose))
    async def fsm_bc_compose(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        await state.update_data(bc_msg_id=msg.message_id, bc_chat_id=msg.chat.id)
        await state.set_state(AdminBroadcastFSM.confirm)
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        filter_type = d.get("bc_filter", "all")
        if filter_type == "all":
            users = await get_all_verified_users(clone_id)
        else:
            users = await get_paying_users(clone_id)
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="✅ Send Now", callback_data=f"bc:send:{clone_id}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data=f"rd:broadcast:{clone_id}"),
        )
        await msg.answer(f"📢 Ready to send to <b>{len(users)} users</b>.", reply_markup=kb.as_markup())

    @router.callback_query(F.data.startswith("bc:send:"), StateFilter(AdminBroadcastFSM.confirm))
    async def cb_bc_send(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        d = await state.get_data()
        await state.clear()
        clone_id = d.get("admin_clone_id", _cid(cb, 2))
        filter_type = d.get("bc_filter", "all")
        if filter_type == "all":
            users = await get_all_verified_users(clone_id)
        else:
            users = await get_paying_users(clone_id)
        src_chat, src_msg = d["bc_chat_id"], d["bc_msg_id"]
        sent, failed = 0, 0
        progress = await cb.message.answer(f"📢 Sending to {len(users)} users…")  # type: ignore[union-attr]
        for i, user in enumerate(users):
            try:
                await cb.bot.forward_message(user["user_id"], src_chat, src_msg)  # type: ignore[union-attr]
                sent += 1
            except Exception:
                failed += 1
            if (i + 1) % 20 == 0:
                try:
                    await progress.edit_text(f"📢 Progress: {i+1}/{len(users)}…")
                except Exception:
                    pass
            await asyncio.sleep(0.05)
        await progress.edit_text(f"✅ Broadcast done: {sent} sent, {failed} failed.")
        await cb.answer()

    # ═══════════════ COUPONS ══════════════════════════════════════════════════

    @router.callback_query(F.data.startswith("cp:toggle:"))
    async def cb_cp_toggle(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, cid, active = int(parts[2]), int(parts[3]), bool(int(parts[4]))
        await toggle_coupon(clone_id, cid, active)
        await cb.answer("Updated")
        await _send_coupons_menu(cb, clone_id)

    @router.callback_query(F.data.startswith("cp:add:"))
    async def cb_cp_add(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        suggested = random_coupon_code()
        await state.set_state(AdminCouponFSM.add_code)
        await state.update_data(admin_clone_id=clone_id)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text=f"Use {suggested}", callback_data=f"cp:use_code:{clone_id}:{suggested}"))
        await cb.message.edit_text("🎟 Enter coupon code or use suggested:", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.callback_query(F.data.startswith("cp:use_code:"))
    async def cb_cp_use_code(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, code = int(parts[2]), parts[3]
        await state.update_data(cp_code=code, admin_clone_id=clone_id)
        await state.set_state(AdminCouponFSM.add_type)
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="₹ Flat", callback_data=f"cp:type:{clone_id}:flat"),
            InlineKeyboardButton(text="% Percent", callback_data=f"cp:type:{clone_id}:percent"),
        )
        await cb.message.edit_text(f"🎟 Code: <b>{code}</b>\nDiscount type:", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminCouponFSM.add_code))
    async def fsm_cp_code(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        await state.update_data(cp_code=(msg.text or "").upper())
        await state.set_state(AdminCouponFSM.add_type)
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="₹ Flat", callback_data=f"cp:type:{clone_id}:flat"),
            InlineKeyboardButton(text="% Percent", callback_data=f"cp:type:{clone_id}:percent"),
        )
        await msg.answer("🎟 Discount type:", reply_markup=kb.as_markup())

    @router.callback_query(F.data.startswith("cp:type:"))
    async def cb_cp_type(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, disc_type = int(parts[2]), parts[3]
        await state.update_data(cp_type=disc_type, admin_clone_id=clone_id)
        await state.set_state(AdminCouponFSM.add_value)
        await cb.message.edit_text(f"🎟 Enter discount value ({'₹' if disc_type == 'flat' else '%'}):")  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminCouponFSM.add_value))
    async def fsm_cp_value(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        try:
            val = float(msg.text or "0")
        except ValueError:
            await msg.answer("❌ Enter a number:"); return
        await state.update_data(cp_value=val)
        await state.set_state(AdminCouponFSM.add_limit)
        await msg.answer("🎟 Usage limit (0 = unlimited):")

    @router.message(StateFilter(AdminCouponFSM.add_limit))
    async def fsm_cp_limit(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        try:
            limit = int(msg.text or "0")
        except ValueError:
            limit = 0
        await state.update_data(cp_limit=limit)
        await state.set_state(AdminCouponFSM.add_expiry)
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⏭ No expiry", callback_data=f"cp:no_expiry:{clone_id}"))
        await msg.answer("🎟 Expiry date? (YYYY-MM-DD or skip):", reply_markup=kb.as_markup())

    @router.message(StateFilter(AdminCouponFSM.add_expiry))
    async def fsm_cp_expiry(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        await state.clear()
        await add_coupon(clone_id, d["cp_code"], d["cp_type"], d["cp_value"], d.get("cp_limit", 0), msg.text or None)
        await msg.answer("✅ Coupon created!")

    @router.callback_query(F.data.startswith("cp:no_expiry:"), StateFilter(AdminCouponFSM.add_expiry))
    async def cb_cp_no_expiry(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", _cid(cb, 2))
        await state.clear()
        await add_coupon(clone_id, d["cp_code"], d["cp_type"], d["cp_value"], d.get("cp_limit", 0), None)
        await cb.answer("✅ Coupon created")
        await _send_coupons_menu(cb, clone_id)

    # ═══════════════ REFERRALS ══════════════════════════════════════════════════

    @router.callback_query(F.data.startswith("ref:set_reward:"))
    async def cb_ref_reward(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        await state.set_state(AdminReferralFSM.set_reward_type)
        await state.update_data(admin_clone_id=clone_id)
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="💸 Discount %", callback_data=f"ref:rtype:{clone_id}:discount"),
            InlineKeyboardButton(text="🎁 Free Unlock", callback_data=f"ref:rtype:{clone_id}:unlock"),
        )
        await cb.message.edit_text("🧑‍🤝‍🧑 Choose reward type:", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.callback_query(F.data.startswith("ref:rtype:"))
    async def cb_ref_rtype(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, rtype = int(parts[2]), parts[3]
        await state.update_data(ref_rtype=rtype, admin_clone_id=clone_id)
        await state.set_state(AdminReferralFSM.set_reward_value)
        label = "discount %" if rtype == "discount" else "days of free access"
        await cb.message.edit_text(f"🧑‍🤝‍🧑 Enter reward value ({label}):")  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminReferralFSM.set_reward_value))
    async def fsm_ref_value(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        await set_clone_setting(clone_id, "referral_reward_type", d["ref_rtype"])
        await set_clone_setting(clone_id, "referral_reward_value", (msg.text or "10").strip())
        await state.clear()
        await msg.answer("✅ Referral reward updated.")

    # ═══════════════ BOT SETTINGS ══════════════════════════════════════════════

    def _cancel_kb(clone_id: int) -> InlineKeyboardBuilder:
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:settings:{clone_id}"))
        return kb

    @router.callback_query(F.data.startswith("bs:welcome:"))
    async def cb_bs_welcome(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        current = await get_clone_setting(clone_id, "welcome_message", "(not set)")
        await state.set_state(AdminSettingsFSM.welcome_message)
        await state.update_data(admin_clone_id=clone_id)
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"✉️ Current:\n<i>{current}</i>\n\nSend new welcome message:",
            reply_markup=_cancel_kb(clone_id).as_markup(),
        )
        await cb.answer()

    @router.message(StateFilter(AdminSettingsFSM.welcome_message))
    async def fsm_bs_welcome(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        d = await state.get_data()
        await set_clone_setting(d.get("admin_clone_id", 0), "welcome_message", msg.text or "")
        await state.clear()
        await msg.answer("✅ Welcome message updated.")

    @router.callback_query(F.data.startswith("bs:banner:"))
    async def cb_bs_banner(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        await state.set_state(AdminSettingsFSM.shop_banner)
        await state.update_data(admin_clone_id=clone_id)
        await cb.message.edit_text("🖼 Send new banner (image or text):", reply_markup=_cancel_kb(clone_id).as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminSettingsFSM.shop_banner))
    async def fsm_bs_banner(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        d = await state.get_data()
        clone_id = d.get("admin_clone_id", 0)
        val = f"photo:{msg.photo[-1].file_id}" if msg.photo else (msg.text or "")
        await set_clone_setting(clone_id, "shop_banner", val)
        await state.clear()
        await msg.answer("✅ Shop banner updated.")

    @router.callback_query(F.data.startswith("bs:demo:"))
    async def cb_bs_demo(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        current = await get_clone_setting(clone_id, "demo_link", "(not set)")
        await state.set_state(AdminSettingsFSM.demo_link)
        await state.update_data(admin_clone_id=clone_id)
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"🔗 Current: <code>{current}</code>\n\nSend a t.me/... link:",
            reply_markup=_cancel_kb(clone_id).as_markup(),
        )
        await cb.answer()

    @router.message(StateFilter(AdminSettingsFSM.demo_link))
    async def fsm_bs_demo(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        url = (msg.text or "").strip()
        if not is_valid_tme_link(url):
            await msg.answer("❌ Must be a t.me/... link:"); return
        d = await state.get_data()
        await set_clone_setting(d.get("admin_clone_id", 0), "demo_link", url)
        await state.clear()
        await msg.answer("✅ Demo link updated.")

    @router.callback_query(F.data.startswith("bs:proof:"))
    async def cb_bs_proof(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        current = await get_clone_setting(clone_id, "proof_channel_link", "(not set)")
        await state.set_state(AdminSettingsFSM.proof_link)
        await state.update_data(admin_clone_id=clone_id)
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"📸 Current: <code>{current}</code>\n\nSend a t.me/... link:",
            reply_markup=_cancel_kb(clone_id).as_markup(),
        )
        await cb.answer()

    @router.message(StateFilter(AdminSettingsFSM.proof_link))
    async def fsm_bs_proof(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        url = (msg.text or "").strip()
        if not is_valid_tme_link(url):
            await msg.answer("❌ Must be a t.me/... link:"); return
        d = await state.get_data()
        await set_clone_setting(d.get("admin_clone_id", 0), "proof_channel_link", url)
        await state.clear()
        await msg.answer("✅ Proof channel updated.")

    @router.callback_query(F.data.startswith("bs:support:"))
    async def cb_bs_support(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        await state.set_state(AdminSettingsFSM.support_contact)
        await state.update_data(admin_clone_id=clone_id)
        await cb.message.edit_text("📞 Send support username or link:", reply_markup=_cancel_kb(clone_id).as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminSettingsFSM.support_contact))
    async def fsm_bs_support(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        d = await state.get_data()
        await set_clone_setting(d.get("admin_clone_id", 0), "support_contact", msg.text or "")
        await state.clear()
        await msg.answer("✅ Support contact updated.")

    @router.callback_query(F.data.startswith("bs:autokick:") & ~F.data.contains("off"))
    async def cb_bs_autokick(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        current = await get_clone_setting(clone_id, "auto_kick_days", "0")
        await state.set_state(AdminSettingsFSM.auto_kick_days)
        await state.update_data(admin_clone_id=clone_id)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="🚫 Disable", callback_data=f"bs:autokick_off:{clone_id}"))
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:settings:{clone_id}"))
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"⏰ Current: {'OFF' if current == '0' else current + ' days'}\n\nEnter days (or disable):",
            reply_markup=kb.as_markup(),
        )
        await cb.answer()

    @router.callback_query(F.data.startswith("bs:autokick_off:"))
    async def cb_bs_autokick_off(cb: CallbackQuery, state: FSMContext) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        await state.clear()
        await set_clone_setting(clone_id, "auto_kick_days", "0")
        await cb.answer("Auto-kick disabled")
        await _send_settings_menu(cb, clone_id)

    @router.message(StateFilter(AdminSettingsFSM.auto_kick_days))
    async def fsm_bs_autokick(msg: Message, state: FSMContext) -> None:
        if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
        try:
            days = int(msg.text or "0")
        except ValueError:
            await msg.answer("❌ Enter a valid number:"); return
        d = await state.get_data()
        await set_clone_setting(d.get("admin_clone_id", 0), "auto_kick_days", str(days))
        await state.clear()
        await msg.answer(f"✅ Auto-kick set to {days} days.")

    # ═══════════════ STATS CHART + ORDER DETAIL ════════════════════════════════

    @router.callback_query(F.data.startswith("stats:chart:"))
    async def cb_stats_chart(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        clone_id = _cid(cb, 2)
        from shared.handlers.admin.stats import send_stats_chart
        await send_stats_chart(cb, clone_id)

    @router.callback_query(F.data.startswith("admin:order_detail:"))
    async def cb_order_detail(cb: CallbackQuery) -> None:
        if not _is_admin(cb.from_user.id): return await cb.answer("⛔", show_alert=True)
        parts = cb.data.split(":")  # type: ignore[union-attr]
        clone_id, order_id = int(parts[2]), int(parts[3])
        from shared.database import get_order, get_package, get_user
        from shared.utils import fmt_dt
        order = await get_order(clone_id, order_id)
        if not order:
            return await cb.answer("Order not found.", show_alert=True)
        pkg = await get_package(clone_id, order["package_id"])
        user = await get_user(clone_id, order["user_id"])
        uname = f"@{user['username']}" if user and user.get("username") else str(order["user_id"])
        text = (
            f"<b>Order #{order['order_num']}</b>\n\n"
            f"👤 {uname}\n"
            f"📦 {pkg['name'] if pkg else '?'} — ₹{order['amount']:.0f}\n"
            f"💵 {order['method']}\n"
            f"🔢 UTR: <code>{order['utr']}</code>\n"
            f"⏳ Status: {order['status']}\n"
            f"📅 {fmt_dt(order['created_at'])}"
        )
        inbox_id = order.get("inbox_id", 0)
        kb = InlineKeyboardBuilder()
        if order["status"] == "pending" and inbox_id:
            kb.row(
                InlineKeyboardButton(text="✅ Approve", callback_data=f"order:approve:{inbox_id}:{clone_id}"),
                InlineKeyboardButton(text="❌ Reject", callback_data=f"order:reject:{inbox_id}:{clone_id}"),
            )
        kb.row(InlineKeyboardButton(text="⬅️ Back", callback_data=f"rd:stats:{clone_id}"))
        await cb.message.edit_text(text, reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    return router
