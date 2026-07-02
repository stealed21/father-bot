"""Admin panel — Payment methods management."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from shared.database import (
    add_payment_method,
    delete_payment_method,
    get_payment_methods,
    toggle_payment_method,
    update_payment_method,
)
from shared.states import AdminPaymentFSM


async def send_payments_menu(cb: CallbackQuery, clone_id: int) -> None:
    methods = await get_payment_methods(clone_id)
    kb = InlineKeyboardBuilder()
    for m in methods:
        icon = "🟢" if m["enabled"] else "🔴"
        inherited = "🔗" if m.get("inherited") else "✏️"
        kb.row(
            InlineKeyboardButton(
                text=f"{icon} {inherited} {m['method_name']}",
                callback_data=f"pm:toggle:{clone_id}:{m['id']}:{1 - m['enabled']}"
            ),
            InlineKeyboardButton(text="🗑", callback_data=f"pm:del:{clone_id}:{m['id']}"),
        )
    kb.row(InlineKeyboardButton(text="➕ Add Method", callback_data=f"pm:add:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            "<b>💳 Payment Methods</b>\n\n🔗 Inherited  ✏️ Custom\nTap to toggle ON/OFF",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer("<b>💳 Payment Methods</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]
    await cb.answer()


def register_payment_handlers(router: Router, clone_id: int) -> None:

    @router.callback_query(F.data.startswith(f"pm:toggle:{clone_id}:"))
    async def cb_pm_toggle(cb: CallbackQuery) -> None:
        parts = cb.data.split(":")  # type: ignore[union-attr]
        mid, enabled = int(parts[3]), bool(int(parts[4]))
        await toggle_payment_method(clone_id, mid, enabled)
        await cb.answer("Updated")
        await send_payments_menu(cb, clone_id)

    @router.callback_query(F.data.startswith(f"pm:del:{clone_id}:"))
    async def cb_pm_del(cb: CallbackQuery) -> None:
        mid = int(cb.data.split(":")[3])  # type: ignore[union-attr]
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="✅ Yes, delete", callback_data=f"pm:del_confirm:{clone_id}:{mid}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data=f"rd:payments:{clone_id}"),
        )
        await cb.message.edit_text("⚠️ Delete this payment method?", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.callback_query(F.data.startswith(f"pm:del_confirm:{clone_id}:"))
    async def cb_pm_del_confirm(cb: CallbackQuery) -> None:
        mid = int(cb.data.split(":")[3])  # type: ignore[union-attr]
        await delete_payment_method(clone_id, mid)
        await cb.answer("Deleted")
        await send_payments_menu(cb, clone_id)

    @router.callback_query(F.data == f"pm:add:{clone_id}")
    async def cb_pm_add(cb: CallbackQuery, state: FSMContext) -> None:
        await state.set_state(AdminPaymentFSM.add_name)
        await state.update_data(_pay_clone_id=clone_id)
        await cb.message.edit_text("💳 Enter method name (e.g. UPI, Crypto, PayPal):")  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminPaymentFSM.add_name))
    async def fsm_pm_name(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_pay_clone_id") != clone_id:
            return
        await state.update_data(pm_name=msg.text)
        await state.set_state(AdminPaymentFSM.add_details)
        await msg.answer("💳 Enter payment details (UPI ID, wallet address, account info):")

    @router.message(StateFilter(AdminPaymentFSM.add_details))
    async def fsm_pm_details(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_pay_clone_id") != clone_id:
            return
        await state.update_data(pm_details=msg.text)
        await state.set_state(AdminPaymentFSM.add_qr)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⏭ Skip QR", callback_data=f"pm:skip_qr:{clone_id}"))
        await msg.answer("💳 Send QR image (or skip):", reply_markup=kb.as_markup())

    @router.callback_query(F.data == f"pm:skip_qr:{clone_id}")
    async def cb_pm_skip_qr(cb: CallbackQuery, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_pay_clone_id") != clone_id:
            return await cb.answer()
        await state.clear()
        await add_payment_method(clone_id, d["pm_name"], d["pm_details"], None, inherited=0)
        await cb.answer("✅ Added")
        await send_payments_menu(cb, clone_id)

    @router.message(StateFilter(AdminPaymentFSM.add_qr))
    async def fsm_pm_qr(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_pay_clone_id") != clone_id:
            return
        qr = msg.photo[-1].file_id if msg.photo else None
        await state.clear()
        await add_payment_method(clone_id, d["pm_name"], d["pm_details"], qr, inherited=0)
        await msg.answer("✅ Payment method added.")
