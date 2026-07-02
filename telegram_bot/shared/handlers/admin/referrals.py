"""Admin panel — Referral system management."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from shared.database import get_clone_setting, get_referral_leaderboard, set_clone_setting
from shared.states import AdminReferralFSM


async def send_referrals_menu(cb: CallbackQuery, clone_id: int) -> None:
    reward_type = await get_clone_setting(clone_id, "referral_reward_type", "discount")
    reward_val = await get_clone_setting(clone_id, "referral_reward_value", "10")
    leaderboard = await get_referral_leaderboard(clone_id, limit=5)

    lb_lines = []
    for i, row in enumerate(leaderboard):
        medal = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"][i]
        uname = f"@{row['username']}" if row.get("username") else str(row["referrer_id"])
        lb_lines.append(f"{medal} {uname} — {row['refs']} referrals")
    lb_text = "\n".join(lb_lines) or "No referrals yet."

    reward_display = f"{reward_val}% discount" if reward_type == "discount" else f"₹{reward_val} credit"

    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="✏️ Change Reward", callback_data=f"ref:set_reward:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))

    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"<b>🧑‍🤝‍🧑 Referral System</b>\n\n"
            f"Reward per referral: <b>{reward_display}</b>\n\n"
            f"<b>🏆 Top Referrers:</b>\n{lb_text}",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer("<b>🧑‍🤝‍🧑 Referrals</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]
    await cb.answer()


def register_referral_handlers(router: Router, clone_id: int) -> None:

    @router.callback_query(F.data == f"ref:set_reward:{clone_id}")
    async def cb_ref_reward(cb: CallbackQuery, state: FSMContext) -> None:
        await state.set_state(AdminReferralFSM.set_reward_type)
        await state.update_data(_ref_clone_id=clone_id)
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="🎁 Free Unlock", callback_data=f"ref:rtype:{clone_id}:unlock"),
            InlineKeyboardButton(text="💸 Discount %", callback_data=f"ref:rtype:{clone_id}:discount"),
        )
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:referrals:{clone_id}"))
        await cb.message.edit_text("🧑‍🤝‍🧑 Choose reward type:", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.callback_query(F.data.startswith(f"ref:rtype:{clone_id}:"))
    async def cb_ref_rtype(cb: CallbackQuery, state: FSMContext) -> None:
        rtype = cb.data.split(":")[3]  # type: ignore[union-attr]
        await state.update_data(ref_rtype=rtype, _ref_clone_id=clone_id)
        await state.set_state(AdminReferralFSM.set_reward_value)
        label = "discount %" if rtype == "discount" else "days of free access"
        await cb.message.edit_text(f"🧑‍🤝‍🧑 Enter reward value ({label}):")  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminReferralFSM.set_reward_value))
    async def fsm_ref_value(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_ref_clone_id") != clone_id:
            return
        await set_clone_setting(clone_id, "referral_reward_type", d["ref_rtype"])
        await set_clone_setting(clone_id, "referral_reward_value", (msg.text or "10").strip())
        await state.clear()
        await msg.answer("✅ Referral reward updated.")
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="🧑‍🤝‍🧑 Referrals", callback_data=f"rd:referrals:{clone_id}"))
        await msg.answer("Return to menu:", reply_markup=kb.as_markup())
