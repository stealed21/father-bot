"""Clone bot — storefront handlers (shop menu, package list/detail, coupon)."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from shared.database import (
    count_recent_purchases,
    get_clone_setting,
    get_coupon,
    get_packages,
    get_user,
    set_demo_clicked,
    set_user_language,
    upsert_user,
)
from shared.locales import t
from shared.states import Storefront
from shared.utils import discount_line, generate_referral_code, utcnow_str


def _persistent_kb(lang: str) -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardBuilder()
    kb.row(
        KeyboardButton(text=t("buy_access", lang)),
        KeyboardButton(text=t("my_orders", lang)),
    )
    kb.row(
        KeyboardButton(text=t("help", lang)),
        KeyboardButton(text=t("language", lang)),
    )
    return kb.as_markup(resize_keyboard=True)


def make_router(clone_id: int) -> Router:
    router = Router()

    # ── /start — verify & onboard ──────────────────────────────────────────

    @router.message(Command("start"))
    async def cmd_start(msg: Message, state: FSMContext) -> None:
        user = msg.from_user
        if not user:
            return
        args = msg.text.split() if msg.text else []
        ref_code: str | None = None
        channel_hint: str | None = None

        if len(args) > 1:
            param = args[1]
            if param.startswith("verify_"):
                channel_hint = param[len("verify_"):]
            elif param.startswith("ref_"):
                ref_code = param[len("ref_"):]

        existing = await get_user(clone_id, user.id)
        ref_code_for_user = generate_referral_code(user.id)

        # Resolve referred_by
        referred_by: str | None = None
        if ref_code and (not existing or not existing.get("is_verified")):
            # find referrer
            from shared.database import get_all_verified_users
            all_users = await get_all_verified_users(clone_id)
            for u in all_users:
                if u.get("referral_code") == ref_code and u["user_id"] != user.id:
                    referred_by = ref_code
                    from shared.database import add_referral
                    await add_referral(clone_id, u["user_id"], user.id, utcnow_str())
                    break

        await upsert_user(
            clone_id,
            user.id,
            user.username,
            user.first_name,
            channel_hint,
            utcnow_str(),
            ref_code_for_user,
            referred_by,
        )

        lang = existing.get("language", "en") if existing else "en"
        welcome = await get_clone_setting(clone_id, "welcome_message", "👋 Welcome! You've been verified.")
        await msg.answer(welcome, reply_markup=_persistent_kb(lang))

        # Send welcome content
        content_items = await _get_content(clone_id)
        for item in content_items:
            await _send_content_item(msg.bot, user.id, item)  # type: ignore[arg-type]

        # Auto-approve the join request (if triggered from verify link)
        # The actual approval is done by the Pyrogram userbot; here we just confirm.
        if channel_hint:
            try:
                from aiogram import Bot
                bot_info = await msg.bot.get_me()  # type: ignore[union-attr]
            except Exception:
                pass

    # ── Persistent keyboard handlers ───────────────────────────────────────

    @router.message(F.text.func(lambda t_: t_ in (t("buy_access", "en"), t("buy_access", "hi"))))
    async def kb_buy(msg: Message, state: FSMContext) -> None:
        user_row = await get_user(clone_id, msg.from_user.id)  # type: ignore[union-attr]
        lang = user_row.get("language", "en") if user_row else "en"
        await _show_store(msg, clone_id, lang, state)

    @router.message(F.text.func(lambda t_: t_ in (t("my_orders", "en"), t("my_orders", "hi"))))
    async def kb_my_orders(msg: Message) -> None:
        user_row = await get_user(clone_id, msg.from_user.id)  # type: ignore[union-attr]
        lang = user_row.get("language", "en") if user_row else "en"
        from shared.handlers.orders import show_my_orders
        await show_my_orders(msg, clone_id, lang)

    @router.message(F.text.func(lambda t_: t_ in (t("help", "en"), t("help", "hi"))))
    async def kb_help(msg: Message) -> None:
        user_row = await get_user(clone_id, msg.from_user.id)  # type: ignore[union-attr]
        lang = user_row.get("language", "en") if user_row else "en"
        support = await get_clone_setting(clone_id, "support_contact", "@support")
        await msg.answer(t("help_text", lang, support_contact=support))

    @router.message(F.text.func(lambda t_: t_ in (t("language", "en"), t("language", "hi"))))
    async def kb_language(msg: Message) -> None:
        user_row = await get_user(clone_id, msg.from_user.id)  # type: ignore[union-attr]
        lang = user_row.get("language", "en") if user_row else "en"
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en"),
            InlineKeyboardButton(text="🇮🇳 हिंदी", callback_data="lang:hi"),
        )
        await msg.answer(t("choose_language", lang), reply_markup=kb.as_markup())

    @router.callback_query(F.data.startswith("lang:"))
    async def cb_set_lang(cb: CallbackQuery) -> None:
        new_lang = cb.data.split(":")[1]  # type: ignore[union-attr]
        await set_user_language(clone_id, cb.from_user.id, new_lang)
        await cb.message.edit_text(t("language_set", new_lang))  # type: ignore[union-attr]
        await cb.answer()

    # ── Store: buy access ──────────────────────────────────────────────────

    @router.callback_query(F.data == "store:buy")
    async def cb_buy(cb: CallbackQuery, state: FSMContext) -> None:
        user_row = await get_user(clone_id, cb.from_user.id)
        lang = user_row.get("language", "en") if user_row else "en"
        await _show_store(cb.message, clone_id, lang, state)  # type: ignore[arg-type]
        await cb.answer()

    # ── Package detail ─────────────────────────────────────────────────────

    @router.callback_query(F.data.startswith("pkg:"))
    async def cb_package(cb: CallbackQuery, state: FSMContext) -> None:
        pkg_id = int(cb.data.split(":")[1])  # type: ignore[union-attr]
        user_row = await get_user(clone_id, cb.from_user.id)
        lang = user_row.get("language", "en") if user_row else "en"
        from shared.database import get_package
        pkg = await get_package(clone_id, pkg_id)
        if not pkg:
            return await cb.answer("Package not found.", show_alert=True)

        disc = discount_line(pkg["price"], pkg.get("discount_percent", 0))
        text = t(
            "package_detail", lang,
            name=pkg["name"],
            price=f"{pkg['price']:.0f}",
            discount_line=f"\n{disc}" if disc else "",
            description=pkg.get("description") or "—",
            duration=pkg.get("duration_days", 30),
        )
        kb = InlineKeyboardBuilder()
        demo_link = await get_clone_setting(clone_id, "demo_link", "")
        if demo_link:
            kb.row(InlineKeyboardButton(text=t("see_demo", lang), url=demo_link,
                                        callback_data=None))  # type: ignore[arg-type]
        kb.row(InlineKeyboardButton(text="🎟 Have a coupon?", callback_data=f"coupon:{pkg_id}"))
        kb.row(InlineKeyboardButton(text=t("buy_now", lang), callback_data=f"buynow:{pkg_id}:0"))
        kb.row(InlineKeyboardButton(text=t("back", lang), callback_data="store:buy"))

        await state.update_data(current_pkg_id=pkg_id)
        await state.set_state(Storefront.package_detail)
        try:
            await cb.message.edit_text(text, reply_markup=kb.as_markup())  # type: ignore[union-attr]
        except Exception:
            await cb.message.answer(text, reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    # ── Demo link click tracking ───────────────────────────────────────────

    @router.callback_query(F.data.startswith("demo_track:"))
    async def cb_demo_track(cb: CallbackQuery) -> None:
        await set_demo_clicked(clone_id, cb.from_user.id, utcnow_str())
        await cb.answer()

    # ── Coupon ─────────────────────────────────────────────────────────────

    @router.callback_query(F.data.startswith("coupon:"))
    async def cb_coupon(cb: CallbackQuery, state: FSMContext) -> None:
        pkg_id = int(cb.data.split(":")[1])  # type: ignore[union-attr]
        user_row = await get_user(clone_id, cb.from_user.id)
        lang = user_row.get("language", "en") if user_row else "en"
        await state.update_data(coupon_pkg_id=pkg_id)
        await state.set_state(Storefront.coupon)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text=t("back", lang), callback_data=f"pkg:{pkg_id}"))
        await cb.message.edit_text(t("enter_coupon", lang), reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(Storefront.coupon))
    async def fsm_coupon(msg: Message, state: FSMContext) -> None:
        data = await state.get_data()
        pkg_id = data.get("coupon_pkg_id", 0)
        user_row = await get_user(clone_id, msg.from_user.id)  # type: ignore[union-attr]
        lang = user_row.get("language", "en") if user_row else "en"
        code = (msg.text or "").strip().upper()
        coupon = await get_coupon(clone_id, code)
        from shared.database import get_package
        pkg = await get_package(clone_id, pkg_id)
        if not coupon or not pkg:
            await msg.answer(t("coupon_invalid", lang))
            return
        price = pkg["price"]
        if coupon["discount_type"] == "flat":
            discount = min(coupon["discount_value"], price)
        else:
            discount = price * coupon["discount_value"] / 100
        new_total = max(0, price - discount)
        await state.update_data(
            applied_coupon_id=coupon["id"],
            applied_coupon_code=code,
            coupon_discount=discount,
            final_price=new_total,
        )
        await state.set_state(Storefront.package_detail)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text=t("buy_now", lang), callback_data=f"buynow:{pkg_id}:{discount}"))
        kb.row(InlineKeyboardButton(text=t("back", lang), callback_data=f"pkg:{pkg_id}"))
        await msg.answer(
            t("coupon_applied", lang, code=code, discount=f"{discount:.0f}", total=f"{new_total:.0f}"),
            reply_markup=kb.as_markup(),
        )

    return router


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_content(clone_id: int) -> list[dict]:
    return await get_content(clone_id)


async def _send_content_item(bot, user_id: int, item: dict) -> None:
    ft = item["file_type"]
    caption = item.get("caption") or ""
    try:
        if ft == "photo":
            await bot.send_photo(user_id, item["file_id"], caption=caption)
        elif ft == "video":
            await bot.send_video(user_id, item["file_id"], caption=caption)
        elif ft == "document":
            await bot.send_document(user_id, item["file_id"], caption=caption)
    except Exception:
        pass


async def _show_store(msg: Message, clone_id: int, lang: str, state: FSMContext) -> None:
    packages = await get_packages(clone_id)
    recent = await count_recent_purchases(clone_id, 24)
    demo_link = await get_clone_setting(clone_id, "demo_link", "")
    proof_link = await get_clone_setting(clone_id, "proof_channel_link", "")

    header = t("store_header", lang, recent_purchases=recent)
    kb = InlineKeyboardBuilder()

    if demo_link:
        kb.row(InlineKeyboardButton(text=t("see_demo", lang), url=demo_link))
    if proof_link:
        kb.row(InlineKeyboardButton(text="📸 See Testimonials", url=proof_link))

    for pkg in packages:
        disc = pkg.get("discount_percent", 0)
        label = f"📦 {pkg['name']} — ₹{pkg['price']:.0f}"
        if disc:
            label += f"  🔥 {disc:.0f}% OFF"
        kb.row(InlineKeyboardButton(text=label, callback_data=f"pkg:{pkg['id']}"))

    await state.set_state(Storefront.browsing)
    try:
        await msg.edit_text(header, reply_markup=kb.as_markup())  # type: ignore[union-attr]
    except Exception:
        await msg.answer(header, reply_markup=kb.as_markup())
