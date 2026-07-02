"""Admin panel — Pricing & Menu (packages CRUD)."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from shared.database import (
    add_package,
    delete_package,
    get_package,
    get_packages,
    move_package,
    update_package,
)
from shared.states import AdminPricingFSM
from shared.utils import discount_line


async def send_pricing_menu(cb: CallbackQuery, clone_id: int) -> None:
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
    kb.row(InlineKeyboardButton(text="👁 Preview (buyer view)", callback_data=f"price:preview:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"<b>💰 Pricing & Menu</b>  ({len(pkgs)} packages)\n\n"
            "🔗 = inherited from father defaults  ✏️ = custom",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer(  # type: ignore[union-attr]
            f"<b>💰 Pricing & Menu</b>",
            reply_markup=kb.as_markup(),
        )
    await cb.answer()


def register_pricing_handlers(router: Router, clone_id: int) -> None:
    """Register clone-specific pricing FSM handlers onto the given router."""

    @router.callback_query(F.data == f"price:add:{clone_id}")
    async def cb_add_pkg(cb: CallbackQuery, state: FSMContext) -> None:
        await state.set_state(AdminPricingFSM.add_name)
        await state.update_data(_pricing_clone_id=clone_id)
        await cb.message.edit_text("📦 Enter package name:")  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminPricingFSM.add_name))
    async def fsm_pkg_name(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_pricing_clone_id") != clone_id:
            return
        await state.update_data(pkg_name=msg.text)
        await state.set_state(AdminPricingFSM.add_description)
        await msg.answer("📦 Description (what buyers get):")

    @router.message(StateFilter(AdminPricingFSM.add_description))
    async def fsm_pkg_desc(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_pricing_clone_id") != clone_id:
            return
        await state.update_data(pkg_desc=msg.text)
        await state.set_state(AdminPricingFSM.add_price)
        await msg.answer("📦 Price (₹):")

    @router.message(StateFilter(AdminPricingFSM.add_price))
    async def fsm_pkg_price(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_pricing_clone_id") != clone_id:
            return
        try:
            price = float(msg.text or "0")
        except ValueError:
            await msg.answer("❌ Enter a valid number:")
            return
        await state.update_data(pkg_price=price)
        await state.set_state(AdminPricingFSM.add_discount)
        await msg.answer("📦 Discount % (0 for none):")

    @router.message(StateFilter(AdminPricingFSM.add_discount))
    async def fsm_pkg_disc(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_pricing_clone_id") != clone_id:
            return
        try:
            disc = float(msg.text or "0")
        except ValueError:
            disc = 0.0
        await state.update_data(pkg_disc=disc)
        await state.set_state(AdminPricingFSM.add_duration)
        await msg.answer("📦 Validity (days):")

    @router.message(StateFilter(AdminPricingFSM.add_duration))
    async def fsm_pkg_dur(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_pricing_clone_id") != clone_id:
            return
        try:
            dur = int(msg.text or "30")
        except ValueError:
            dur = 30
        await state.update_data(pkg_dur=dur)
        await state.set_state(AdminPricingFSM.add_delivery)
        await msg.answer("📦 Auto-delivery message (link/text sent to buyer on approval):")

    @router.message(StateFilter(AdminPricingFSM.add_delivery))
    async def fsm_pkg_delivery(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_pricing_clone_id") != clone_id:
            return
        pkgs = await get_packages(clone_id)
        await add_package(
            clone_id, d["pkg_name"], d["pkg_desc"], d["pkg_price"],
            d["pkg_disc"], d["pkg_dur"], msg.text or "", len(pkgs), inherited=0,
        )
        await state.clear()
        await msg.answer("✅ Package added!")
        # Re-show menu
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="💰 Pricing Menu", callback_data=f"rd:pricing:{clone_id}"))
        await msg.answer("Open pricing menu:", reply_markup=kb.as_markup())

    @router.callback_query(F.data.startswith(f"price:up:{clone_id}:"))
    async def cb_pkg_up(cb: CallbackQuery) -> None:
        pkg_id = int(cb.data.split(":")[3])  # type: ignore[union-attr]
        await move_package(clone_id, pkg_id, -1)
        await cb.answer("Moved up")
        await send_pricing_menu(cb, clone_id)

    @router.callback_query(F.data.startswith(f"price:down:{clone_id}:"))
    async def cb_pkg_down(cb: CallbackQuery) -> None:
        pkg_id = int(cb.data.split(":")[3])  # type: ignore[union-attr]
        await move_package(clone_id, pkg_id, 1)
        await cb.answer("Moved down")
        await send_pricing_menu(cb, clone_id)

    @router.callback_query(F.data.startswith(f"price:del:{clone_id}:"))
    async def cb_pkg_del(cb: CallbackQuery) -> None:
        pkg_id = int(cb.data.split(":")[3])  # type: ignore[union-attr]
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="✅ Yes, delete", callback_data=f"price:del_confirm:{clone_id}:{pkg_id}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data=f"rd:pricing:{clone_id}"),
        )
        await cb.message.edit_text("⚠️ Delete this package? This cannot be undone.", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.callback_query(F.data.startswith(f"price:del_confirm:{clone_id}:"))
    async def cb_pkg_del_confirm(cb: CallbackQuery) -> None:
        pkg_id = int(cb.data.split(":")[3])  # type: ignore[union-attr]
        await delete_package(clone_id, pkg_id)
        await cb.answer("Deleted")
        await send_pricing_menu(cb, clone_id)

    @router.callback_query(F.data.startswith(f"price:preview:{clone_id}"))
    async def cb_pkg_preview(cb: CallbackQuery) -> None:
        pkgs = await get_packages(clone_id)
        lines = ["<b>👁 Buyer Preview:</b>\n"]
        for p in pkgs:
            disc = discount_line(p["price"], p.get("discount_percent", 0))
            label = f"📦 {p['name']} — ₹{p['price']:.0f}"
            if disc:
                label += f"  🔥{p['discount_percent']:.0f}% OFF"
            lines.append(label)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⬅️ Back", callback_data=f"rd:pricing:{clone_id}"))
        await cb.message.edit_text("\n".join(lines), reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()
