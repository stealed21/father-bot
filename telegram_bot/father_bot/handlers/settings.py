"""Father bot — default template settings FSM."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import SUPER_ADMIN_IDS
from shared.father_db import (
    add_default_content,
    add_default_package,
    add_default_payment_method,
    delete_default_content,
    delete_default_package,
    delete_default_payment,
    get_default_content,
    get_default_packages,
    get_default_payment_methods,
    get_setting,
    set_setting,
    toggle_default_payment,
)
from shared.states import FatherSettings
from shared.utils import utcnow_str

router = Router()


def _is_admin(uid: int) -> bool:
    return uid in SUPER_ADMIN_IDS


def settings_menu_kb() -> InlineKeyboardBuilder:
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="✉️ Welcome Message", callback_data="fs:welcome"))
    kb.row(InlineKeyboardButton(text="🖼 Shop Banner", callback_data="fs:banner"))
    kb.row(
        InlineKeyboardButton(text="🔗 Demo Link", callback_data="fs:demo"),
        InlineKeyboardButton(text="📸 Proof Channel", callback_data="fs:proof"),
    )
    kb.row(InlineKeyboardButton(text="💳 Payment Methods", callback_data="fs:payments"))
    kb.row(InlineKeyboardButton(text="📹 Content Library", callback_data="fs:content"))
    kb.row(InlineKeyboardButton(text="📦 Package Templates", callback_data="fs:packages"))
    kb.row(InlineKeyboardButton(text="⬅️ Back", callback_data="father:menu"))
    return kb


@router.callback_query(F.data == "father:settings")
async def cb_settings(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await cb.message.edit_text(  # type: ignore[union-attr]
        "⚙️ <b>Default Template Settings</b>\n\n"
        "These defaults are copied into every new clone on creation.\n"
        "Existing clones that have not customised a field will also reflect changes.",
        reply_markup=settings_menu_kb().as_markup(),
    )
    await cb.answer()


# ── Welcome message ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "fs:welcome")
async def cb_fs_welcome(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    current = await get_setting("default_welcome_message") or "(not set)"
    await state.set_state(FatherSettings.welcome_message)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data="father:settings"))
    await cb.message.edit_text(  # type: ignore[union-attr]
        f"<b>✉️ Default Welcome Message</b>\n\nCurrent:\n<i>{current}</i>\n\n"
        "Send the new welcome message:",
        reply_markup=kb.as_markup(),
    )
    await cb.answer()


@router.message(StateFilter(FatherSettings.welcome_message))
async def fsm_welcome(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    await set_setting("default_welcome_message", msg.text or "")
    await state.clear()
    await msg.answer("✅ Default welcome message updated.", reply_markup=settings_menu_kb().as_markup())


# ── Shop banner ───────────────────────────────────────────────────────────────

@router.callback_query(F.data == "fs:banner")
async def cb_fs_banner(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await state.set_state(FatherSettings.shop_banner)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data="father:settings"))
    await cb.message.edit_text(  # type: ignore[union-attr]
        "🖼 Send the new default shop banner (image or text):",
        reply_markup=kb.as_markup(),
    )
    await cb.answer()


@router.message(StateFilter(FatherSettings.shop_banner))
async def fsm_banner(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    if msg.photo:
        file_id = msg.photo[-1].file_id
        await set_setting("default_shop_banner", f"photo:{file_id}")
    else:
        await set_setting("default_shop_banner", msg.text or "")
    await state.clear()
    await msg.answer("✅ Default shop banner updated.", reply_markup=settings_menu_kb().as_markup())


# ── Demo link ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "fs:demo")
async def cb_fs_demo(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    current = await get_setting("default_demo_link") or "(not set)"
    await state.set_state(FatherSettings.demo_link)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data="father:settings"))
    await cb.message.edit_text(  # type: ignore[union-attr]
        f"🔗 <b>Default Demo Link</b>\n\nCurrent: <code>{current}</code>\n\n"
        "Send a valid t.me/... link:",
        reply_markup=kb.as_markup(),
    )
    await cb.answer()


@router.message(StateFilter(FatherSettings.demo_link))
async def fsm_demo(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    from shared.utils import is_valid_tme_link
    url = (msg.text or "").strip()
    if not is_valid_tme_link(url):
        await msg.answer("❌ Must be a valid t.me/... link. Try again:")
        return
    await set_setting("default_demo_link", url)
    await state.clear()
    await msg.answer("✅ Default demo link updated.", reply_markup=settings_menu_kb().as_markup())


# ── Proof/testimonial channel ─────────────────────────────────────────────────

@router.callback_query(F.data == "fs:proof")
async def cb_fs_proof(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    current = await get_setting("default_proof_channel_link") or "(not set)"
    await state.set_state(FatherSettings.proof_channel_link)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data="father:settings"))
    await cb.message.edit_text(  # type: ignore[union-attr]
        f"📸 <b>Default Proof/Testimonials Channel</b>\n\nCurrent: <code>{current}</code>\n\n"
        "Send a valid t.me/... link:",
        reply_markup=kb.as_markup(),
    )
    await cb.answer()


@router.message(StateFilter(FatherSettings.proof_channel_link))
async def fsm_proof(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    from shared.utils import is_valid_tme_link
    url = (msg.text or "").strip()
    if not is_valid_tme_link(url):
        await msg.answer("❌ Must be a valid t.me/... link. Try again:")
        return
    await set_setting("default_proof_channel_link", url)
    await state.clear()
    await msg.answer("✅ Default proof channel updated.", reply_markup=settings_menu_kb().as_markup())


# ── Default payment methods ───────────────────────────────────────────────────

@router.callback_query(F.data == "fs:payments")
async def cb_fs_payments(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    methods = await get_default_payment_methods()
    kb = InlineKeyboardBuilder()
    for m in methods:
        icon = "🟢" if m["enabled"] else "🔴"
        kb.row(
            InlineKeyboardButton(text=f"{icon} {m['method_name']}", callback_data="noop"),
            InlineKeyboardButton(text="🗑", callback_data=f"fs:del_pay:{m['id']}"),
            InlineKeyboardButton(text="Toggle", callback_data=f"fs:tog_pay:{m['id']}:{1-m['enabled']}"),
        )
    kb.row(InlineKeyboardButton(text="➕ Add Method", callback_data="fs:add_pay"))
    kb.row(InlineKeyboardButton(text="⬅️ Back", callback_data="father:settings"))
    await cb.message.edit_text(  # type: ignore[union-attr]
        "💳 <b>Default Payment Methods</b>\n\nThese are copied into new clones.",
        reply_markup=kb.as_markup(),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("fs:del_pay:"))
async def cb_del_pay(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    mid = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    await delete_default_payment(mid)
    await cb.answer("Deleted")
    await cb_fs_payments(cb)


@router.callback_query(F.data.startswith("fs:tog_pay:"))
async def cb_tog_pay(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    parts = cb.data.split(":")  # type: ignore[union-attr]
    mid, enabled = int(parts[2]), bool(int(parts[3]))
    await toggle_default_payment(mid, enabled)
    await cb.answer("Updated")
    await cb_fs_payments(cb)


@router.callback_query(F.data == "fs:add_pay")
async def cb_add_pay(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await state.set_state(FatherSettings.add_payment_method_name)
    await cb.message.edit_text("💳 Enter payment method name (e.g. UPI, Crypto):")  # type: ignore[union-attr]
    await cb.answer()


@router.message(StateFilter(FatherSettings.add_payment_method_name))
async def fsm_pay_name(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    await state.update_data(pay_name=msg.text)
    await state.set_state(FatherSettings.add_payment_method_details)
    await msg.answer("💳 Enter payment details (UPI ID, wallet address, account info, etc.):")


@router.message(StateFilter(FatherSettings.add_payment_method_details))
async def fsm_pay_details(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    await state.update_data(pay_details=msg.text)
    await state.set_state(FatherSettings.add_payment_method_qr)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⏭ Skip QR", callback_data="fs:skip_qr"))
    await msg.answer("💳 Send a QR image (or skip):", reply_markup=kb.as_markup())


@router.callback_query(F.data == "fs:skip_qr")
async def cb_skip_qr(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    data = await state.get_data()
    await state.clear()
    await add_default_payment_method(data["pay_name"], data["pay_details"], None)
    await cb.answer("✅ Method added")
    await cb_fs_payments(cb)


@router.message(StateFilter(FatherSettings.add_payment_method_qr))
async def fsm_pay_qr(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    data = await state.get_data()
    qr_file_id = msg.photo[-1].file_id if msg.photo else None
    await state.clear()
    await add_default_payment_method(data["pay_name"], data["pay_details"], qr_file_id)
    await msg.answer("✅ Default payment method added.", reply_markup=settings_menu_kb().as_markup())


# ── Default content ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "fs:content")
async def cb_fs_content(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    items = await get_default_content()
    kb = InlineKeyboardBuilder()
    for i, item in enumerate(items):
        label = f"#{i+1} {item['file_type']} — {(item.get('caption') or 'no caption')[:30]}"
        kb.row(
            InlineKeyboardButton(text=label, callback_data="noop"),
            InlineKeyboardButton(text="🗑", callback_data=f"fs:del_content:{item['id']}"),
        )
    kb.row(InlineKeyboardButton(text="➕ Add Content", callback_data="fs:add_content"))
    kb.row(InlineKeyboardButton(text="⬅️ Back", callback_data="father:settings"))
    await cb.message.edit_text(  # type: ignore[union-attr]
        f"📹 <b>Default Content Library</b>  ({len(items)} items)\n\nSent to users on join + every {3}h drip.",
        reply_markup=kb.as_markup(),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("fs:del_content:"))
async def cb_del_content(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    cid = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    await delete_default_content(cid)
    await cb.answer("Deleted")
    await cb_fs_content(cb)


@router.callback_query(F.data == "fs:add_content")
async def cb_add_content(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await state.set_state(FatherSettings.add_content)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data="fs:content"))
    await cb.message.edit_text("📹 Send a photo, video, or document to add to the default content library:", reply_markup=kb.as_markup())  # type: ignore[union-attr]
    await cb.answer()


@router.message(StateFilter(FatherSettings.add_content))
async def fsm_add_content(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    file_id, file_type = None, None
    if msg.photo:
        file_id, file_type = msg.photo[-1].file_id, "photo"
    elif msg.video:
        file_id, file_type = msg.video.file_id, "video"
    elif msg.document:
        file_id, file_type = msg.document.file_id, "document"
    if not file_id:
        await msg.answer("❌ Please send a photo, video, or document.")
        return
    items = await get_default_content()
    await add_default_content(file_id, file_type, msg.caption or "", len(items), utcnow_str())
    await state.clear()
    await msg.answer("✅ Content added to default library.")


# ── Default packages ──────────────────────────────────────────────────────────

@router.callback_query(F.data == "fs:packages")
async def cb_fs_packages(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    pkgs = await get_default_packages()
    kb = InlineKeyboardBuilder()
    for p in pkgs:
        label = f"📦 {p['name']} — ₹{p['price']:.0f}"
        kb.row(
            InlineKeyboardButton(text=label, callback_data="noop"),
            InlineKeyboardButton(text="🗑", callback_data=f"fs:del_pkg:{p['id']}"),
        )
    kb.row(InlineKeyboardButton(text="➕ Add Package", callback_data="fs:add_pkg"))
    kb.row(InlineKeyboardButton(text="⬅️ Back", callback_data="father:settings"))
    await cb.message.edit_text(  # type: ignore[union-attr]
        f"📦 <b>Default Package Templates</b>  ({len(pkgs)} packages)",
        reply_markup=kb.as_markup(),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("fs:del_pkg:"))
async def cb_del_pkg(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    pid = int(cb.data.split(":")[2])  # type: ignore[union-attr]
    await delete_default_package(pid)
    await cb.answer("Deleted")
    await cb_fs_packages(cb)


@router.callback_query(F.data == "fs:add_pkg")
async def cb_add_pkg_start(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await state.set_state(FatherSettings.add_package_name)
    await cb.message.edit_text("📦 Enter package name:")  # type: ignore[union-attr]
    await cb.answer()


@router.message(StateFilter(FatherSettings.add_package_name))
async def fsm_pkg_name(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
    await state.update_data(pkg_name=msg.text); await state.set_state(FatherSettings.add_package_description)
    await msg.answer("📦 Enter package description (what buyers get):")


@router.message(StateFilter(FatherSettings.add_package_description))
async def fsm_pkg_desc(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
    await state.update_data(pkg_desc=msg.text); await state.set_state(FatherSettings.add_package_price)
    await msg.answer("📦 Enter price (e.g. 499):")


@router.message(StateFilter(FatherSettings.add_package_price))
async def fsm_pkg_price(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
    try:
        price = float(msg.text or "0")
    except ValueError:
        await msg.answer("❌ Enter a valid number:"); return
    await state.update_data(pkg_price=price); await state.set_state(FatherSettings.add_package_discount)
    await msg.answer("📦 Discount % (0 for none):")


@router.message(StateFilter(FatherSettings.add_package_discount))
async def fsm_pkg_discount(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
    try:
        disc = float(msg.text or "0")
    except ValueError:
        disc = 0.0
    await state.update_data(pkg_disc=disc); await state.set_state(FatherSettings.add_package_duration)
    await msg.answer("📦 Validity in days (e.g. 30):")


@router.message(StateFilter(FatherSettings.add_package_duration))
async def fsm_pkg_duration(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
    try:
        dur = int(msg.text or "30")
    except ValueError:
        dur = 30
    await state.update_data(pkg_dur=dur); await state.set_state(FatherSettings.add_package_delivery)
    await msg.answer("📦 Auto-delivery message (sent to buyer on approval, e.g. channel link):")


@router.message(StateFilter(FatherSettings.add_package_delivery))
async def fsm_pkg_delivery(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id): return  # type: ignore[union-attr]
    data = await state.get_data()
    await state.clear()
    pkgs = await get_default_packages()
    await add_default_package(
        data["pkg_name"], data["pkg_desc"], data["pkg_price"],
        data["pkg_disc"], data["pkg_dur"], msg.text or "", len(pkgs),
    )
    await msg.answer("✅ Default package template added.", reply_markup=settings_menu_kb().as_markup())
