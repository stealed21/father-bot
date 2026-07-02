"""Admin panel — Per-clone bot settings FSM."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from shared.database import get_all_clone_settings, get_clone_setting, set_clone_setting
from shared.states import AdminSettingsFSM
from shared.utils import is_valid_tme_link


async def send_settings_menu(cb: CallbackQuery, clone_id: int) -> None:
    s = await get_all_clone_settings(clone_id)
    auto_kick = s.get("auto_kick_days", "0")
    support = s.get("support_contact", "—")
    demo = s.get("demo_link", "—")
    proof = s.get("proof_channel_link", "—")

    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="✉️ Welcome Message", callback_data=f"bs:welcome:{clone_id}"))
    kb.row(InlineKeyboardButton(text="🖼 Shop Banner", callback_data=f"bs:banner:{clone_id}"))
    kb.row(
        InlineKeyboardButton(text="🔗 Demo Link", callback_data=f"bs:demo:{clone_id}"),
        InlineKeyboardButton(text="📸 Proof Channel", callback_data=f"bs:proof:{clone_id}"),
    )
    kb.row(InlineKeyboardButton(text="📞 Support Contact", callback_data=f"bs:support:{clone_id}"))
    kick_label = f"⏰ Auto-kick: {'OFF' if auto_kick == '0' else auto_kick + ' days'}"
    kb.row(InlineKeyboardButton(text=kick_label, callback_data=f"bs:autokick:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))

    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"<b>⚙️ Bot Settings</b>\n\n"
            f"🔗 Demo: {demo}\n"
            f"📸 Proof: {proof}\n"
            f"📞 Support: {support}\n"
            f"⏰ Auto-kick: {'OFF' if auto_kick == '0' else auto_kick + ' days'}",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer("<b>⚙️ Bot Settings</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]
    await cb.answer()


def register_settings_handlers(router: Router, clone_id: int) -> None:

    def _cancel_kb() -> InlineKeyboardBuilder:
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:settings:{clone_id}"))
        return kb

    @router.callback_query(F.data == f"bs:welcome:{clone_id}")
    async def cb_bs_welcome(cb: CallbackQuery, state: FSMContext) -> None:
        current = await get_clone_setting(clone_id, "welcome_message", "(not set)")
        await state.set_state(AdminSettingsFSM.welcome_message)
        await state.update_data(_bs_clone_id=clone_id)
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"✉️ <b>Welcome Message</b>\n\nCurrent:\n<i>{current}</i>\n\nSend new message:",
            reply_markup=_cancel_kb().as_markup(),
        )
        await cb.answer()

    @router.message(StateFilter(AdminSettingsFSM.welcome_message))
    async def fsm_bs_welcome(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_bs_clone_id") != clone_id:
            return
        await set_clone_setting(clone_id, "welcome_message", msg.text or "")
        await state.clear()
        await msg.answer("✅ Welcome message updated.")

    @router.callback_query(F.data == f"bs:banner:{clone_id}")
    async def cb_bs_banner(cb: CallbackQuery, state: FSMContext) -> None:
        await state.set_state(AdminSettingsFSM.shop_banner)
        await state.update_data(_bs_clone_id=clone_id)
        await cb.message.edit_text("🖼 Send new shop banner (image or text):", reply_markup=_cancel_kb().as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminSettingsFSM.shop_banner))
    async def fsm_bs_banner(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_bs_clone_id") != clone_id:
            return
        if msg.photo:
            await set_clone_setting(clone_id, "shop_banner", f"photo:{msg.photo[-1].file_id}")
        else:
            await set_clone_setting(clone_id, "shop_banner", msg.text or "")
        await state.clear()
        await msg.answer("✅ Shop banner updated.")

    @router.callback_query(F.data == f"bs:demo:{clone_id}")
    async def cb_bs_demo(cb: CallbackQuery, state: FSMContext) -> None:
        current = await get_clone_setting(clone_id, "demo_link", "(not set)")
        await state.set_state(AdminSettingsFSM.demo_link)
        await state.update_data(_bs_clone_id=clone_id)
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"🔗 <b>Demo Link</b>\n\nCurrent: <code>{current}</code>\n\nSend a t.me/... link:",
            reply_markup=_cancel_kb().as_markup(),
        )
        await cb.answer()

    @router.message(StateFilter(AdminSettingsFSM.demo_link))
    async def fsm_bs_demo(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_bs_clone_id") != clone_id:
            return
        url = (msg.text or "").strip()
        if not is_valid_tme_link(url):
            await msg.answer("❌ Must be a valid t.me/... link. Try again:")
            return
        await set_clone_setting(clone_id, "demo_link", url)
        await state.clear()
        await msg.answer("✅ Demo link updated.")

    @router.callback_query(F.data == f"bs:proof:{clone_id}")
    async def cb_bs_proof(cb: CallbackQuery, state: FSMContext) -> None:
        current = await get_clone_setting(clone_id, "proof_channel_link", "(not set)")
        await state.set_state(AdminSettingsFSM.proof_link)
        await state.update_data(_bs_clone_id=clone_id)
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"📸 <b>Proof/Testimonials Channel</b>\n\nCurrent: <code>{current}</code>\n\nSend a t.me/... link:",
            reply_markup=_cancel_kb().as_markup(),
        )
        await cb.answer()

    @router.message(StateFilter(AdminSettingsFSM.proof_link))
    async def fsm_bs_proof(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_bs_clone_id") != clone_id:
            return
        url = (msg.text or "").strip()
        if not is_valid_tme_link(url):
            await msg.answer("❌ Must be a valid t.me/... link. Try again:")
            return
        await set_clone_setting(clone_id, "proof_channel_link", url)
        await state.clear()
        await msg.answer("✅ Proof channel updated.")

    @router.callback_query(F.data == f"bs:support:{clone_id}")
    async def cb_bs_support(cb: CallbackQuery, state: FSMContext) -> None:
        current = await get_clone_setting(clone_id, "support_contact", "(not set)")
        await state.set_state(AdminSettingsFSM.support_contact)
        await state.update_data(_bs_clone_id=clone_id)
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"📞 <b>Support Contact</b>\n\nCurrent: {current}\n\nSend username or link:",
            reply_markup=_cancel_kb().as_markup(),
        )
        await cb.answer()

    @router.message(StateFilter(AdminSettingsFSM.support_contact))
    async def fsm_bs_support(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_bs_clone_id") != clone_id:
            return
        await set_clone_setting(clone_id, "support_contact", msg.text or "")
        await state.clear()
        await msg.answer("✅ Support contact updated.")

    @router.callback_query(F.data == f"bs:autokick:{clone_id}")
    async def cb_bs_autokick(cb: CallbackQuery, state: FSMContext) -> None:
        current = await get_clone_setting(clone_id, "auto_kick_days", "0")
        await state.set_state(AdminSettingsFSM.auto_kick_days)
        await state.update_data(_bs_clone_id=clone_id)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="🚫 Disable auto-kick", callback_data=f"bs:autokick_off:{clone_id}"))
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:settings:{clone_id}"))
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"⏰ <b>Auto-kick</b>\n\nCurrent: {'OFF' if current == '0' else current + ' days'}\n\n"
            "Enter number of days after which unpaid users are kicked (or disable):",
            reply_markup=kb.as_markup(),
        )
        await cb.answer()

    @router.callback_query(F.data == f"bs:autokick_off:{clone_id}")
    async def cb_bs_autokick_off(cb: CallbackQuery, state: FSMContext) -> None:
        await state.clear()
        await set_clone_setting(clone_id, "auto_kick_days", "0")
        await cb.answer("Auto-kick disabled")
        await send_settings_menu(cb, clone_id)

    @router.message(StateFilter(AdminSettingsFSM.auto_kick_days))
    async def fsm_bs_autokick(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_bs_clone_id") != clone_id:
            return
        try:
            days = int(msg.text or "0")
        except ValueError:
            await msg.answer("❌ Enter a valid number of days:")
            return
        await set_clone_setting(clone_id, "auto_kick_days", str(days))
        await state.clear()
        await msg.answer(f"✅ Auto-kick set to {days} days.")
