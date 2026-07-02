"""Admin panel — Coupons & discount codes."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from shared.database import add_coupon, get_all_coupons, toggle_coupon
from shared.states import AdminCouponFSM
from shared.utils import fmt_dt, random_coupon_code


async def send_coupons_menu(cb: CallbackQuery, clone_id: int) -> None:
    coupons = await get_all_coupons(clone_id)
    kb = InlineKeyboardBuilder()
    for c in coupons:
        icon = "🟢" if c["is_active"] else "🔴"
        exp = f" (exp {fmt_dt(c.get('expiry_at'))})" if c.get("expiry_at") else ""
        label = f"{icon} {c['code']} — {c['discount_type']} {c['discount_value']}{exp}"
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
            f"<b>🎟 Coupons & Discount Codes</b>  ({len(coupons)} total)",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer("<b>🎟 Coupons</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]
    await cb.answer()


def register_coupon_handlers(router: Router, clone_id: int) -> None:

    @router.callback_query(F.data.startswith(f"cp:toggle:{clone_id}:"))
    async def cb_cp_toggle(cb: CallbackQuery) -> None:
        parts = cb.data.split(":")  # type: ignore[union-attr]
        cid, active = int(parts[3]), bool(int(parts[4]))
        await toggle_coupon(clone_id, cid, active)
        await cb.answer("Updated")
        await send_coupons_menu(cb, clone_id)

    @router.callback_query(F.data == f"cp:add:{clone_id}")
    async def cb_cp_add(cb: CallbackQuery, state: FSMContext) -> None:
        suggested = random_coupon_code()
        await state.set_state(AdminCouponFSM.add_code)
        await state.update_data(_cp_clone_id=clone_id)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text=f"Use {suggested}", callback_data=f"cp:use_code:{clone_id}:{suggested}"))
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:coupons:{clone_id}"))
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"🎟 Enter coupon code (or use suggested):",
            reply_markup=kb.as_markup(),
        )
        await cb.answer()

    @router.callback_query(F.data.startswith(f"cp:use_code:{clone_id}:"))
    async def cb_cp_use_code(cb: CallbackQuery, state: FSMContext) -> None:
        code = cb.data.split(":")[3]  # type: ignore[union-attr]
        await state.update_data(cp_code=code, _cp_clone_id=clone_id)
        await state.set_state(AdminCouponFSM.add_type)
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="₹ Flat amount", callback_data=f"cp:type:{clone_id}:flat"),
            InlineKeyboardButton(text="% Percentage", callback_data=f"cp:type:{clone_id}:percent"),
        )
        await cb.message.edit_text(f"🎟 Code: <b>{code}</b>\n\nDiscount type:", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminCouponFSM.add_code))
    async def fsm_cp_code(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_cp_clone_id") != clone_id:
            return
        await state.update_data(cp_code=(msg.text or "").upper())
        await state.set_state(AdminCouponFSM.add_type)
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="₹ Flat amount", callback_data=f"cp:type:{clone_id}:flat"),
            InlineKeyboardButton(text="% Percentage", callback_data=f"cp:type:{clone_id}:percent"),
        )
        await msg.answer("🎟 Discount type:", reply_markup=kb.as_markup())

    @router.callback_query(F.data.startswith(f"cp:type:{clone_id}:"))
    async def cb_cp_type(cb: CallbackQuery, state: FSMContext) -> None:
        disc_type = cb.data.split(":")[3]  # type: ignore[union-attr]
        await state.update_data(cp_type=disc_type)
        await state.set_state(AdminCouponFSM.add_value)
        label = "₹ amount" if disc_type == "flat" else "%"
        await cb.message.edit_text(f"🎟 Enter discount value ({label}):")  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminCouponFSM.add_value))
    async def fsm_cp_value(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_cp_clone_id") != clone_id:
            return
        try:
            val = float(msg.text or "0")
        except ValueError:
            await msg.answer("❌ Enter a number:")
            return
        await state.update_data(cp_value=val)
        await state.set_state(AdminCouponFSM.add_limit)
        await msg.answer("🎟 Usage limit (0 = unlimited):")

    @router.message(StateFilter(AdminCouponFSM.add_limit))
    async def fsm_cp_limit(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_cp_clone_id") != clone_id:
            return
        try:
            limit = int(msg.text or "0")
        except ValueError:
            limit = 0
        await state.update_data(cp_limit=limit)
        await state.set_state(AdminCouponFSM.add_expiry)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⏭ No expiry", callback_data=f"cp:no_expiry:{clone_id}"))
        await msg.answer("🎟 Expiry date? (YYYY-MM-DD, or skip):", reply_markup=kb.as_markup())

    @router.message(StateFilter(AdminCouponFSM.add_expiry))
    async def fsm_cp_expiry(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_cp_clone_id") != clone_id:
            return
        expiry = (msg.text or "").strip() or None
        await _save_coupon(msg, state, clone_id, d, expiry)

    @router.callback_query(F.data == f"cp:no_expiry:{clone_id}", StateFilter(AdminCouponFSM.add_expiry))
    async def cb_cp_no_expiry(cb: CallbackQuery, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_cp_clone_id") != clone_id:
            return await cb.answer()
        await state.clear()
        await add_coupon(clone_id, d["cp_code"], d["cp_type"], d["cp_value"], d.get("cp_limit", 0), None)
        await cb.answer("✅ Coupon created")
        await send_coupons_menu(cb, clone_id)


async def _save_coupon(msg: Message, state: FSMContext, clone_id: int, d: dict, expiry: str | None) -> None:
    await state.clear()
    await add_coupon(clone_id, d["cp_code"], d["cp_type"], d["cp_value"], d.get("cp_limit", 0), expiry)
    await msg.answer("✅ Coupon created!")
