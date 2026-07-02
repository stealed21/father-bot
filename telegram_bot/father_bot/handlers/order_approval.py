"""Father bot — centralised order approval inbox."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import SUPER_ADMIN_IDS
from shared.database import (
    approve_order,
    get_order_by_inbox,
    get_package,
    get_user,
    reject_order,
)
from shared.father_db import get_clone, resolve_inbox_order
from shared.locales import t
from shared.states import OrderApproveEdit, OrderReject
from shared.utils import utcnow_str

router = Router()


def _is_admin(uid: int) -> bool:
    return uid in SUPER_ADMIN_IDS


def order_action_kb(inbox_id: int) -> InlineKeyboardBuilder:
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="✅ Approve & Send", callback_data=f"order:approve:{inbox_id}"),
        InlineKeyboardButton(text="✏️ Approve & Edit", callback_data=f"order:edit:{inbox_id}"),
    )
    kb.row(InlineKeyboardButton(text="❌ Reject", callback_data=f"order:reject:{inbox_id}"))
    return kb


async def send_order_card(bot, admin_id: int, clone_id: int, clone_order_id: int,
                           inbox_id: int, clone_channel_name: str = "") -> int:
    """Forward screenshot + send order details card. Returns admin message ID."""
    clone = await get_clone(clone_id)
    bot_username = clone.get("bot_username", "?") if clone else "?"

    order = await get_order_by_inbox(clone_id, inbox_id)
    if not order:
        return 0

    pkg = await get_package(clone_id, order["package_id"])
    user = await get_user(clone_id, order["user_id"])
    pkg_name = pkg["name"] if pkg else "?"
    delivery_msg = (pkg.get("delivery_message") or "") if pkg else ""
    uname = f"@{user['username']}" if user and user.get("username") else str(order["user_id"])
    channel_label = f" / {clone_channel_name}" if clone_channel_name else ""

    # Forward the screenshot
    if order.get("screenshot_file_id"):
        try:
            await bot.send_photo(
                admin_id,
                photo=order["screenshot_file_id"],
                caption=f"📎 Payment screenshot for Order #{order['order_num']}",
            )
        except Exception:
            pass

    card_text = (
        f"🆕 <b>New Order #{order['order_num']}</b> — "
        f"[from @{bot_username}{channel_label}]\n\n"
        f"👤 {uname} (id: <code>{order['user_id']}</code>)\n"
        f"📦 {pkg_name} — ₹{order['amount']:.0f}\n"
        f"💵 Method: {order['method']}\n"
        f"🔢 UTR: <code>{order['utr']}</code>\n"
    )
    if order.get("coupon_code"):
        card_text += f"🎟 Coupon: {order['coupon_code']} (-₹{order['discount_amount']:.0f})\n"

    if delivery_msg:
        card_text += f"\n📨 Auto-delivery message ready:\n<i>{delivery_msg}</i>"

    sent = await bot.send_message(
        admin_id,
        card_text,
        reply_markup=order_action_kb(inbox_id).as_markup(),
    )
    return sent.message_id


# ── Approve & Send ────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("order:approve:"))
async def cb_approve_order(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)

    inbox_id = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    # We need to know clone_id from the inbox row — stored in callback data via state
    # Since we don't have FSM state here, parse from message text (clone_id embedded)
    # A cleaner approach: store clone_id:order_id in callback_data
    # We encode as order:approve:<inbox_id>:<clone_id>
    parts = cb.data.split(":")  # type: ignore[union-attr]
    if len(parts) < 4:
        return await cb.answer("⚠️ Missing clone context. Use updated order cards.", show_alert=True)

    clone_id = int(parts[3])
    order = await get_order_by_inbox(clone_id, inbox_id)
    if not order:
        return await cb.answer("Order not found.", show_alert=True)

    pkg = await get_package(clone_id, order["package_id"])
    delivery_msg = (pkg.get("delivery_message") or "Your access has been granted.") if pkg else "Your access has been granted."
    now = utcnow_str()

    await approve_order(clone_id, order["id"], delivery_msg, now)
    await resolve_inbox_order(inbox_id, "approved", cb.from_user.id, now)

    # Notify buyer
    user = await get_user(clone_id, order["user_id"])
    lang = user.get("language", "en") if user else "en"
    try:
        from aiogram import Bot as _Bot
        clone_info = await get_clone(clone_id)
        clone_bot = _Bot(token=clone_info["bot_token"])  # type: ignore[index]
        await clone_bot.send_message(
            order["user_id"],
            t("order_approved", lang, delivery_message=delivery_msg),
        )
        # Post-approval feedback prompt
        feedback_kb = InlineKeyboardBuilder()
        for star in ["⭐", "⭐⭐", "⭐⭐⭐", "⭐⭐⭐⭐", "⭐⭐⭐⭐⭐"]:
            rating = len(star.replace("️", ""))
            feedback_kb.button(text=star, callback_data=f"fb:{order['id']}:{rating}")
        await clone_bot.send_message(
            order["user_id"],
            t("feedback_prompt", lang),
            reply_markup=feedback_kb.adjust(5).as_markup(),
        )
        await clone_bot.session.close()
    except Exception:
        pass

    await cb.message.edit_reply_markup(reply_markup=None)  # type: ignore[union-attr]
    await cb.message.reply(f"✅ Order #{order['order_num']} approved and delivery sent.")  # type: ignore[union-attr]
    await cb.answer("Approved!")


# ── Approve & Edit Message ────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("order:edit:"))
async def cb_approve_edit(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    parts = cb.data.split(":")  # type: ignore[union-attr]
    if len(parts) < 4:
        return await cb.answer("⚠️ Missing clone context.", show_alert=True)
    inbox_id, clone_id = int(parts[2]), int(parts[3])
    await state.update_data(approve_edit_inbox_id=inbox_id, approve_edit_clone_id=clone_id)
    await state.set_state(OrderApproveEdit.message)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="❌ Cancel", callback_data=f"order:approve:{inbox_id}:{clone_id}"))
    await cb.message.reply(  # type: ignore[union-attr]
        "✏️ Type the custom delivery message for this order only:",
        reply_markup=kb.as_markup(),
    )
    await cb.answer()


@router.message(StateFilter(OrderApproveEdit.message))
async def fsm_approve_edit_msg(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    data = await state.get_data()
    inbox_id = data["approve_edit_inbox_id"]
    clone_id = data["approve_edit_clone_id"]
    custom_msg = msg.text or ""
    await state.clear()

    order = await get_order_by_inbox(clone_id, inbox_id)
    if not order:
        await msg.answer("⚠️ Order not found.")
        return

    now = utcnow_str()
    await approve_order(clone_id, order["id"], custom_msg, now)
    await resolve_inbox_order(inbox_id, "approved", msg.from_user.id, now)  # type: ignore[union-attr]

    user = await get_user(clone_id, order["user_id"])
    lang = user.get("language", "en") if user else "en"
    try:
        from aiogram import Bot as _Bot
        clone_info = await get_clone(clone_id)
        clone_bot = _Bot(token=clone_info["bot_token"])  # type: ignore[index]
        await clone_bot.send_message(
            order["user_id"],
            t("order_approved", lang, delivery_message=custom_msg),
        )
        await clone_bot.session.close()
    except Exception:
        pass

    await msg.answer(f"✅ Order #{order['order_num']} approved with custom message.")


# ── Reject ────────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("order:reject:"))
async def cb_reject_order(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    parts = cb.data.split(":")  # type: ignore[union-attr]
    if len(parts) < 4:
        return await cb.answer("⚠️ Missing clone context.", show_alert=True)
    inbox_id, clone_id = int(parts[2]), int(parts[3])
    await state.update_data(reject_inbox_id=inbox_id, reject_clone_id=clone_id)
    await state.set_state(OrderReject.reason)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⏭ Skip reason", callback_data=f"order:reject_skip:{inbox_id}:{clone_id}"))
    await cb.message.reply("❌ Enter rejection reason (or skip):", reply_markup=kb.as_markup())  # type: ignore[union-attr]
    await cb.answer()


@router.message(StateFilter(OrderReject.reason))
async def fsm_reject_reason(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    data = await state.get_data()
    reason = msg.text or "No reason provided."
    await _do_reject(msg, state, data["reject_inbox_id"], data["reject_clone_id"], reason)


@router.callback_query(F.data.startswith("order:reject_skip:"))
async def cb_reject_skip(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await state.clear()
    parts = cb.data.split(":")  # type: ignore[union-attr]
    inbox_id, clone_id = int(parts[2]), int(parts[3])
    await _do_reject(cb, state, inbox_id, clone_id, "Your order was not approved.")
    await cb.answer()


async def _do_reject(event, state: FSMContext, inbox_id: int, clone_id: int, reason: str) -> None:
    await state.clear()
    order = await get_order_by_inbox(clone_id, inbox_id)
    if not order:
        return

    now = utcnow_str()
    await reject_order(clone_id, order["id"], reason)
    await resolve_inbox_order(inbox_id, "rejected", getattr(event, "from_user", None) and event.from_user.id or 0, now)

    user = await get_user(clone_id, order["user_id"])
    lang = user.get("language", "en") if user else "en"
    try:
        from aiogram import Bot as _Bot
        clone_info = await get_clone(clone_id)
        clone_bot = _Bot(token=clone_info["bot_token"])  # type: ignore[index]
        retry_kb = InlineKeyboardBuilder()
        retry_kb.button(text=t("try_again", lang), callback_data="store:buy")
        await clone_bot.send_message(
            order["user_id"],
            t("order_rejected", lang, reason=reason),
            reply_markup=retry_kb.as_markup(),
        )
        await clone_bot.session.close()
    except Exception:
        pass

    msg_obj = event if isinstance(event, Message) else event.message  # type: ignore[union-attr]
    await msg_obj.answer(f"❌ Order #{order['order_num']} rejected.")
