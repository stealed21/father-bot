"""Clone bot — payment flow (method selection → screenshot → UTR → submit)."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from shared.database import (
    create_order,
    get_clone_setting,
    get_package,
    get_payment_methods,
    get_user,
    utr_exists,
    get_next_order_seq,
)
from shared.father_db import (
    get_clone,
    get_clone_channels,
    insert_order_inbox,
    set_inbox_admin_msg,
)
from shared.locales import t
from shared.states import Storefront
from shared.utils import generate_order_num, make_upi_qr, utcnow_str
from config import SUPER_ADMIN_IDS, FATHER_BOT_TOKEN


METHOD_ICONS: dict[str, str] = {
    "upi": "💵",
    "crypto": "₿",
    "paypal": "🅿️",
    "bank": "🏦",
    "binance": "🎁",
}


def _method_icon(name: str) -> str:
    lower = name.lower()
    for k, v in METHOD_ICONS.items():
        if k in lower:
            return v
    return "💳"


def make_router(clone_id: int) -> Router:
    router = Router()

    # ── Buy Now — select payment method ───────────────────────────────────

    @router.callback_query(F.data.startswith("buynow:"))
    async def cb_buy_now(cb: CallbackQuery, state: FSMContext) -> None:
        parts = cb.data.split(":")  # type: ignore[union-attr]
        pkg_id = int(parts[1])
        discount = float(parts[2]) if len(parts) > 2 else 0.0

        user_row = await get_user(clone_id, cb.from_user.id)
        lang = user_row.get("language", "en") if user_row else "en"
        pkg = await get_package(clone_id, pkg_id)
        if not pkg:
            return await cb.answer("Package not found.", show_alert=True)

        final_price = pkg["price"] - discount
        data = await state.get_data()
        coupon_code = data.get("applied_coupon_code")

        await state.update_data(
            pay_pkg_id=pkg_id,
            pay_amount=final_price,
            pay_discount=discount,
            pay_coupon=coupon_code,
        )

        methods = await get_payment_methods(clone_id, enabled_only=True)
        kb = InlineKeyboardBuilder()
        for m in methods:
            icon = _method_icon(m["method_name"])
            kb.button(text=f"{icon} {m['method_name']}", callback_data=f"pay_method:{m['id']}")
        kb.adjust(2)
        kb.row(InlineKeyboardButton(text=t("back", lang), callback_data=f"pkg:{pkg_id}"))

        await state.set_state(Storefront.payment_method)
        await cb.message.edit_text(t("select_payment", lang), reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    # ── Payment method selected ────────────────────────────────────────────

    @router.callback_query(F.data.startswith("pay_method:"), StateFilter(Storefront.payment_method))
    async def cb_payment_method(cb: CallbackQuery, state: FSMContext) -> None:
        method_id = int(cb.data.split(":")[1])  # type: ignore[union-attr]
        user_row = await get_user(clone_id, cb.from_user.id)
        lang = user_row.get("language", "en") if user_row else "en"

        methods = await get_payment_methods(clone_id, enabled_only=True)
        method = next((m for m in methods if m["id"] == method_id), None)
        if not method:
            return await cb.answer("Method unavailable.", show_alert=True)

        data = await state.get_data()
        amount = data.get("pay_amount", 0)
        pkg_id = data.get("pay_pkg_id", 0)

        await state.update_data(pay_method_id=method_id, pay_method_name=method["method_name"])

        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text=t("ive_paid", lang), callback_data="store:ive_paid"))
        kb.row(InlineKeyboardButton(text=t("back", lang), callback_data=f"buynow:{pkg_id}:0"))

        details = method.get("details", "")
        is_upi = "upi" in method["method_name"].lower()

        if is_upi:
            text = t("upi_instructions", lang, upi_id=details, amount=f"{amount:.0f}")
        else:
            text = t("generic_payment", lang, method=method["method_name"], details=details, amount=f"{amount:.0f}")

        if is_upi:
            try:
                qr = make_upi_qr(details, amount)
                await cb.message.answer_photo(qr, caption=text, reply_markup=kb.as_markup())  # type: ignore[union-attr]
                await cb.message.delete()  # type: ignore[union-attr]
            except Exception:
                await cb.message.edit_text(text, reply_markup=kb.as_markup())  # type: ignore[union-attr]
        elif method.get("qr_file_id"):
            await cb.message.answer_photo(method["qr_file_id"], caption=text, reply_markup=kb.as_markup())  # type: ignore[union-attr]
            try:
                await cb.message.delete()  # type: ignore[union-attr]
            except Exception:
                pass
        else:
            await cb.message.edit_text(text, reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    # ── I've Paid → collect screenshot ────────────────────────────────────

    @router.callback_query(F.data == "store:ive_paid")
    async def cb_ive_paid(cb: CallbackQuery, state: FSMContext) -> None:
        user_row = await get_user(clone_id, cb.from_user.id)
        lang = user_row.get("language", "en") if user_row else "en"
        await state.set_state(Storefront.awaiting_screenshot)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text=t("back", lang), callback_data="store:buy"))
        await cb.message.edit_text(t("send_screenshot", lang), reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    # ── Screenshot received → collect UTR ─────────────────────────────────

    @router.message(StateFilter(Storefront.awaiting_screenshot), F.photo)
    async def fsm_screenshot(msg: Message, state: FSMContext) -> None:
        user_row = await get_user(clone_id, msg.from_user.id)  # type: ignore[union-attr]
        lang = user_row.get("language", "en") if user_row else "en"
        file_id = msg.photo[-1].file_id
        await state.update_data(screenshot_file_id=file_id)
        await state.set_state(Storefront.awaiting_utr)
        await msg.answer(t("screenshot_received", lang))

    @router.message(StateFilter(Storefront.awaiting_screenshot))
    async def fsm_screenshot_not_photo(msg: Message) -> None:
        user_row = await get_user(clone_id, msg.from_user.id)  # type: ignore[union-attr]
        lang = user_row.get("language", "en") if user_row else "en"
        await msg.answer(t("send_screenshot", lang))

    # ── UTR received → submit order ───────────────────────────────────────

    @router.message(StateFilter(Storefront.awaiting_utr))
    async def fsm_utr(msg: Message, state: FSMContext) -> None:
        user_row = await get_user(clone_id, msg.from_user.id)  # type: ignore[union-attr]
        lang = user_row.get("language", "en") if user_row else "en"
        utr = (msg.text or "").strip()
        if not utr:
            await msg.answer("❌ Please enter a valid UTR/Transaction ID.")
            return
        if await utr_exists(clone_id, utr):
            await msg.answer(t("duplicate_utr", lang))
            return

        data = await state.get_data()
        pkg_id = data.get("pay_pkg_id")
        amount = data.get("pay_amount", 0)
        method_name = data.get("pay_method_name", "")
        screenshot_file_id = data.get("screenshot_file_id", "")
        coupon_code = data.get("pay_coupon")
        discount_amount = data.get("pay_discount", 0.0)

        # Determine which channel this user joined through
        user_db = await get_user(clone_id, msg.from_user.id)  # type: ignore[union-attr]
        channel_id = user_db.get("joined_channel_id") if user_db else None

        pkg = await get_package(clone_id, pkg_id)
        delivery_msg = pkg.get("delivery_message") if pkg else None

        # Create order
        now = utcnow_str()
        seq = await get_next_order_seq(clone_id)
        order_num = generate_order_num(seq)

        # Insert into father order inbox first
        inbox_id = await insert_order_inbox(clone_id, 0, now)  # 0 = placeholder

        order_id = await create_order(
            clone_id, order_num, msg.from_user.id, pkg_id, method_name,  # type: ignore[union-attr]
            utr, screenshot_file_id, amount, channel_id, delivery_msg,
            coupon_code, discount_amount, now, inbox_id,
        )

        # Use coupon
        if coupon_code:
            coupon = await get_clone_setting(clone_id, f"_coupon_{coupon_code}", "")
            from shared.database import get_coupon, use_coupon
            c = await get_coupon(clone_id, coupon_code)
            if c:
                await use_coupon(clone_id, c["id"])

        await state.clear()

        # Send order card to father bot admin inbox
        clone_info = await get_clone(clone_id)
        bot_username = clone_info.get("bot_username", "?") if clone_info else "?"

        # Find channel name
        channels = await get_clone_channels(clone_id)
        ch_name = ""
        for ch in channels:
            if ch["channel_id"] == channel_id:
                ch_name = ch.get("channel_name") or channel_id or ""
                break

        try:
            from aiogram import Bot as FatherBot
            fb = FatherBot(token=FATHER_BOT_TOKEN)
            for admin_id in SUPER_ADMIN_IDS:
                # Forward screenshot first (native forward preserves "Forwarded from" header)
                if screenshot_file_id:
                    try:
                        await fb.forward_message(
                            chat_id=admin_id,
                            from_chat_id=msg.chat.id,
                            message_id=msg.message_id,
                        )
                    except Exception:
                        await fb.send_photo(admin_id, screenshot_file_id, caption="📎 Payment screenshot")

                # Send order card
                pkg_name = pkg["name"] if pkg else "?"
                uname = f"@{msg.from_user.username}" if msg.from_user.username else str(msg.from_user.id)  # type: ignore[union-attr]
                channel_label = f" / {ch_name}" if ch_name else ""
                card_text = (
                    f"🆕 <b>New Order #{order_num}</b> — "
                    f"[from @{bot_username}{channel_label}]\n\n"
                    f"👤 {uname} (id: <code>{msg.from_user.id}</code>)\n"  # type: ignore[union-attr]
                    f"📦 {pkg_name} — ₹{amount:.0f}\n"
                    f"💵 Method: {method_name}\n"
                    f"🔢 UTR: <code>{utr}</code>"
                )
                if coupon_code:
                    card_text += f"\n🎟 Coupon: {coupon_code} (-₹{discount_amount:.0f})"
                if delivery_msg:
                    card_text += f"\n\n📨 Auto-delivery message ready:\n<i>{delivery_msg}</i>"

                from aiogram.utils.keyboard import InlineKeyboardBuilder
                from aiogram.types import InlineKeyboardButton
                action_kb = InlineKeyboardBuilder()
                action_kb.row(
                    InlineKeyboardButton(text="✅ Approve & Send", callback_data=f"order:approve:{inbox_id}:{clone_id}"),
                    InlineKeyboardButton(text="✏️ Approve & Edit", callback_data=f"order:edit:{inbox_id}:{clone_id}"),
                )
                action_kb.row(InlineKeyboardButton(text="❌ Reject", callback_data=f"order:reject:{inbox_id}:{clone_id}"))

                sent_msg = await fb.send_message(admin_id, card_text, reply_markup=action_kb.as_markup())
                await set_inbox_admin_msg(inbox_id, sent_msg.message_id)
            await fb.session.close()
        except Exception as e:
            pass  # Don't block user confirmation

        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text=t("my_orders", lang), callback_data="orders:my"))
        await msg.answer(
            t("order_submitted", lang,
              order_num=order_num,
              package=pkg["name"] if pkg else "?",
              amount=f"{amount:.0f}",
              method=method_name),
            reply_markup=kb.as_markup(),
        )

    return router
