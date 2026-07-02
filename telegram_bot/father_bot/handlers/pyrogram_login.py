"""Father bot — Pyrogram login via Telegram chat (no env credentials needed)."""
from __future__ import annotations

import asyncio
import os
import re
from pathlib import Path

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from pyrogram import Client
from pyrogram.errors import (
    BadRequest,
    PhoneNumberInvalid,
    PhoneCodeInvalid,
    PhoneCodeExpired,
    SessionPasswordNeeded,
    PasswordHashInvalid,
)

from config import SUPER_ADMIN_IDS, DATA_DIR
from shared.father_db import (
    delete_pyrogram_credentials,
    get_clone,
    get_clone_channels,
    get_pyrogram_credentials,
    set_pyrogram_credentials,
)
from shared.states import PyrogramLoginFSM
from shared.utils import utcnow_str

router = Router()

# In-memory temporary Pyrogram clients created during login FSM
_pending_clients: dict[int, Client] = {}


def _is_admin(uid: int) -> bool:
    return uid in SUPER_ADMIN_IDS


def _temp_session_name(user_id: int) -> str:
    return f"pending_{user_id}"


def _delete_session_file(user_id: int) -> None:
    for ext in ("", "-journal"):
        try:
            (Path(DATA_DIR) / f"{_temp_session_name(user_id)}.session{ext}").unlink(missing_ok=True)
        except Exception:
            pass


@router.callback_query(F.data == "father:pyrogram_setup")
async def cb_pyrogram_setup(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await state.clear()
    creds = await get_pyrogram_credentials()

    kb = InlineKeyboardBuilder()
    if creds:
        kb.row(InlineKeyboardButton(text="🧹 Process Old Join Requests", callback_data="pyro:process_old"))
        kb.row(InlineKeyboardButton(text="🗑 Logout / Remove Session", callback_data="pyro:logout"))
        kb.row(InlineKeyboardButton(text="⬅️ Menu", callback_data="father:menu"))
        text = (
            f"<b>🔓 Pyrogram Session Active</b>\n\n"
            f"API ID: <code>{creds['api_id']}</code>\n"
            f"You can now spawn clones and handle join requests.\n\n"
            "Use <b>Process Old Join Requests</b> to catch up on pending requests that arrived "
            "before the userbot was running."
        )
    else:
        kb.row(InlineKeyboardButton(text="🔐 Login Now", callback_data="pyro:start_login"))
        kb.row(InlineKeyboardButton(text="⬅️ Menu", callback_data="father:menu"))
        text = (
            "<b>🔐 Pyrogram Login Required</b>\n\n"
            "To monitor channel join requests, the Father Bot needs a real Telegram user session.\n\n"
            "You will enter:\n"
            "1. API ID (from my.telegram.org)\n"
            "2. API Hash (from my.telegram.org)\n"
            "3. Phone number (with country code)\n"
            "4. OTP sent to your Telegram app\n"
            "5. 2FA password (if enabled)\n\n"
            "The session string is saved locally in father.db — no credentials needed in .env."
        )
    try:
        await cb.message.edit_text(text, reply_markup=kb.as_markup())  # type: ignore[union-attr]
    except Exception:
        await cb.message.answer(text, reply_markup=kb.as_markup())  # type: ignore[union-attr]
    await cb.answer()


@router.callback_query(F.data == "pyro:start_login")
async def cb_start_login(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await state.set_state(PyrogramLoginFSM.api_id)
    await state.update_data(_login_user=cb.from_user.id)
    await cb.message.edit_text(  # type: ignore[union-attr]
        "🔐 <b>Step 1/5 — API ID</b>\n\n"
        "Get your API ID from <a href='https://my.telegram.org'>my.telegram.org</a>\n\n"
        "Send it as a number (e.g. <code>12345</code>):",
        reply_markup=InlineKeyboardBuilder().row(
            InlineKeyboardButton(text="⬅️ Cancel", callback_data="father:pyrogram_setup")
        ).as_markup(),
        disable_web_page_preview=True,
    )
    await cb.answer()


@router.message(StateFilter(PyrogramLoginFSM.api_id))
async def fsm_api_id(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    try:
        api_id = int((msg.text or "").strip())
    except ValueError:
        await msg.answer("❌ API ID must be a number. Try again:")
        return
    await state.update_data(api_id=api_id)
    await state.set_state(PyrogramLoginFSM.api_hash)
    await msg.answer(
        "🔐 <b>Step 2/5 — API Hash</b>\n\n"
        "Send your API Hash from <a href='https://my.telegram.org'>my.telegram.org</a>:",
        disable_web_page_preview=True,
    )


@router.message(StateFilter(PyrogramLoginFSM.api_hash))
async def fsm_api_hash(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    api_hash = (msg.text or "").strip()
    if not api_hash:
        await msg.answer("❌ API Hash cannot be empty. Try again:")
        return
    await state.update_data(api_hash=api_hash)
    await state.set_state(PyrogramLoginFSM.phone)
    await msg.answer(
        "🔐 <b>Step 3/5 — Phone Number</b>\n\n"
        "Send your phone number with country code (e.g. <code>+919876543210</code>):"
    )


@router.message(StateFilter(PyrogramLoginFSM.phone))
async def fsm_phone(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    phone = (msg.text or "").strip()
    if not re.match(r"^\+\d{7,15}$", phone):
        await msg.answer("❌ Invalid format. Use +country code + number (e.g. +919876543210):")
        return

    d = await state.get_data()
    user_id = msg.from_user.id  # type: ignore[union-attr]
    await state.update_data(phone=phone)

    # Clean up any previous pending client for this user
    old = _pending_clients.pop(user_id, None)
    if old:
        try:
            await old.stop()
        except Exception:
            pass
    _delete_session_file(user_id)

    progress = await msg.answer("📲 Sending OTP to your Telegram app…")
    try:
        client = Client(
            name=_temp_session_name(user_id),
            api_id=d["api_id"],
            api_hash=d["api_hash"],
            phone_number=phone,
            workdir=DATA_DIR,
            in_memory=False,
        )
        await client.connect()
        sent = await client.send_code(phone)
        _pending_clients[user_id] = client
        await state.update_data(phone_code_hash=sent.phone_code_hash)
        await state.set_state(PyrogramLoginFSM.otp)
        await progress.edit_text(
            "🔐 <b>Step 4/5 — OTP</b>\n\n"
            "Enter the login code you received in your Telegram app (official Telegram, not this bot):"
        )
    except PhoneNumberInvalid:
        await _clear_login(state, user_id)
        await progress.edit_text("❌ Phone number is invalid. Start over: /start")
    except Exception as e:
        await _clear_login(state, user_id)
        await progress.edit_text(f"❌ Could not send OTP: <code>{e}</code>\nStart over: /start")


@router.message(StateFilter(PyrogramLoginFSM.otp))
async def fsm_otp(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    code = (msg.text or "").strip().replace(" ", "")
    if not code.isdigit():
        await msg.answer("❌ OTP must be digits only. Try again:")
        return

    d = await state.get_data()
    user_id = msg.from_user.id  # type: ignore[union-attr]
    phone = d["phone"]
    phone_code_hash = d["phone_code_hash"]
    client = _pending_clients.get(user_id)
    if not client:
        await state.clear()
        await msg.answer("❌ Session expired. Start over: /start")
        return

    try:
        await client.sign_in(phone, phone_code_hash, code)
    except SessionPasswordNeeded:
        await state.set_state(PyrogramLoginFSM.password)
        await msg.answer("🔐 <b>Step 5/5 — 2FA Password</b>\n\nYour account has two-step verification. Send your password:")
        return
    except PhoneCodeInvalid:
        await _clear_login(state, user_id)
        await msg.answer("❌ Invalid OTP. Start over: /start")
        return
    except PhoneCodeExpired:
        await _clear_login(state, user_id)
        await msg.answer("❌ OTP expired. Start over: /start")
        return
    except Exception as e:
        await _clear_login(state, user_id)
        await msg.answer(f"❌ Sign-in failed: <code>{e}</code>\nStart over: /start")
        return

    await _finish_login(msg, state, client, user_id, d)


@router.message(StateFilter(PyrogramLoginFSM.password))
async def fsm_password(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):  # type: ignore[union-attr]
        return
    password = msg.text or ""
    user_id = msg.from_user.id  # type: ignore[union-attr]
    client = _pending_clients.get(user_id)
    if not client:
        await state.clear()
        await msg.answer("❌ Session expired. Start over: /start")
        return

    try:
        await client.check_password(password)
    except PasswordHashInvalid:
        await msg.answer("❌ Wrong 2FA password. Try again:")
        return
    except Exception as e:
        await _clear_login(state, user_id)
        await msg.answer(f"❌ 2FA failed: <code>{e}</code>\nStart over: /start")
        return

    d = await state.get_data()
    await _finish_login(msg, state, client, user_id, d)


async def _finish_login(msg: Message, state: FSMContext, client: Client, user_id: int, d: dict) -> None:
    try:
        session_string = await client.export_session_string()
    except Exception as e:
        await _clear_login(state, user_id)
        await msg.answer(f"❌ Could not export session: <code>{e}</code>\nStart over: /start")
        return

    await set_pyrogram_credentials(d["api_id"], d["api_hash"], session_string)
    await _clear_login(state, user_id)

    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="🧹 Process Old Join Requests", callback_data="pyro:process_old"))
    kb.row(InlineKeyboardButton(text="⬅️ Menu", callback_data="father:menu"))
    await msg.answer(
        "✅ <b>Pyrogram Login Successful</b>\n\n"
        "Session string is saved. You can now create clones and handle channel join requests.\n\n"
        "Tip: Click <b>Process Old Join Requests</b> to catch up on pending requests.",
        reply_markup=kb.as_markup(),
    )


async def _clear_login(state: FSMContext, user_id: int) -> None:
    await state.clear()
    client = _pending_clients.pop(user_id, None)
    if client:
        try:
            await client.disconnect()
        except Exception:
            pass
    _delete_session_file(user_id)


@router.callback_query(F.data == "pyro:logout")
async def cb_logout(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await state.clear()
    await delete_pyrogram_credentials()
    await cb.answer("Logged out")
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            "🗑 Pyrogram session removed.\n\nTap below to log in again.",
            reply_markup=InlineKeyboardBuilder().row(
                InlineKeyboardButton(text="🔐 Login", callback_data="father:pyrogram_setup")
            ).as_markup(),
        )
    except Exception:
        await cb.message.answer("🗑 Pyrogram session removed.")  # type: ignore[union-attr]


@router.callback_query(F.data == "pyro:process_old")
async def cb_process_old(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    creds = await get_pyrogram_credentials()
    if not creds:
        await cb.answer("Login first", show_alert=True)
        return

    progress = await cb.message.answer("🧹 Scanning pending join requests…")  # type: ignore[union-attr]
    await cb.answer()

    total_processed = 0
    try:
        client = Client(
            name=f"old_req_scan_{cb.from_user.id}",
            api_id=creds["api_id"],
            api_hash=creds["api_hash"],
            session_string=creds["session_string"],
            workdir=DATA_DIR,
            in_memory=False,
        )
        await client.start()

        from shared.father_db import get_all_clones
        clones = await get_all_clones()
        for clone in clones:
            if clone["status"] != "active":
                continue
            channels = await get_clone_channels(clone["clone_id"])
            bot_username = clone.get("bot_username") or ""
            if not bot_username:
                continue
            for ch in channels:
                if ch.get("status") != "active":
                    continue
                chat_id = ch["channel_id"]
                try:
                    async for jr in client.get_chat_join_requests(chat_id):
                        user = jr.from_user
                        try:
                            await client.send_message(
                                user.id,
                                f"👋 Welcome! You have a pending join request for our channel.\n\n"
                                f"Tap the bot below to verify and gain access:",
                                reply_markup=InlineKeyboardBuilder().row(
                                    InlineKeyboardButton(
                                        text="✅ Verify Access",
                                        url=f"https://t.me/{bot_username}?start=verify_{chat_id}",
                                    )
                                ).as_markup(),
                            )
                            total_processed += 1
                        except Exception:
                            pass
                        await asyncio.sleep(0.1)
                except Exception as e:
                    # Channel may not be accessible or bot lacks permission
                    pass

        await client.stop()
        try:
            (Path(DATA_DIR) / f"old_req_scan_{cb.from_user.id}.session").unlink(missing_ok=True)
            (Path(DATA_DIR) / f"old_req_scan_{cb.from_user.id}.session-journal").unlink(missing_ok=True)
        except Exception:
            pass
    except Exception as e:
        await progress.edit_text(f"❌ Error scanning old requests: <code>{e}</code>")
        return

    await progress.edit_text(
        f"✅ <b>Old Join Requests Processed</b>\n\n"
        f"Sent verification messages to <b>{total_processed}</b> pending user(s).\n\n"
        f"Note: New join requests will be handled automatically by the clone runner."
    )
