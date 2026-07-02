"""Admin panel — Stats & Orders."""
from __future__ import annotations

import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from aiogram.types import BufferedInputFile, CallbackQuery, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from shared.database import (
    count_users,
    daily_revenue_last_n,
    get_pending_orders,
    revenue_by_channel,
    revenue_by_method,
    total_revenue,
    count_recent_purchases,
    get_package,
    get_user,
)
from shared.utils import fmt_dt


def _back_dash_kb(clone_id: int) -> InlineKeyboardBuilder:
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    return kb


def _revenue_chart(dates: list[str], revenues: list[float]) -> BufferedInputFile:
    fig, ax = plt.subplots(figsize=(8, 3.5))
    if dates:
        ax.bar(dates, revenues, color="#4F8EF7")
        ax.set_title("Daily Revenue — Last 7 Days", fontsize=11, fontweight="bold")
        ax.set_ylabel("₹")
        plt.xticks(rotation=30, ha="right", fontsize=8)
    else:
        ax.text(0.5, 0.5, "No data yet", ha="center", va="center", transform=ax.transAxes)
    plt.tight_layout()
    buf = io.BytesIO()
    plt.savefig(buf, format="PNG", dpi=120)
    plt.close(fig)
    buf.seek(0)
    return BufferedInputFile(buf.read(), filename="stats.png")


async def send_stats(cb: CallbackQuery, clone_id: int) -> None:
    await cb.answer("Loading…")
    users = await count_users(clone_id)
    rev = await total_revenue(clone_id)
    recent = await count_recent_purchases(clone_id, 24)
    pending = await get_pending_orders(clone_id)
    by_method = await revenue_by_method(clone_id)
    by_channel = await revenue_by_channel(clone_id)
    daily = await daily_revenue_last_n(clone_id, 7)

    method_lines = "\n".join(f"  {r['method']}: ₹{r['total']:.0f}" for r in by_method) or "  —"
    channel_lines = "\n".join(
        f"  {r['channel']}: {r['orders']} orders, ₹{r['revenue']:.0f}"
        for r in by_channel
    ) or "  —"

    text = (
        f"<b>📊 Stats & Orders</b>\n\n"
        f"👥 Total users: <b>{users}</b>\n"
        f"💰 Total revenue: <b>₹{rev:,.0f}</b>\n"
        f"🛒 Purchases (24h): <b>{recent}</b>\n"
        f"⏳ Pending orders: <b>{len(pending)}</b>\n\n"
        f"<b>By Method:</b>\n{method_lines}\n\n"
        f"<b>By Channel:</b>\n{channel_lines}"
    )

    kb = InlineKeyboardBuilder()
    if pending:
        for o in pending[:5]:
            pkg = await get_package(clone_id, o["package_id"])
            user = await get_user(clone_id, o["user_id"])
            uname = f"@{user['username']}" if user and user.get("username") else str(o["user_id"])
            pkg_name = pkg["name"] if pkg else "?"
            kb.row(InlineKeyboardButton(
                text=f"⏳ #{o['order_num']} {uname} — {pkg_name}",
                callback_data=f"admin:order_detail:{clone_id}:{o['id']}"
            ))
    kb.row(InlineKeyboardButton(text="📈 Revenue Chart", callback_data=f"stats:chart:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))

    try:
        await cb.message.edit_text(text, reply_markup=kb.as_markup())  # type: ignore[union-attr]
    except Exception:
        await cb.message.answer(text, reply_markup=kb.as_markup())  # type: ignore[union-attr]


async def send_stats_chart(cb: CallbackQuery, clone_id: int) -> None:
    daily = await daily_revenue_last_n(clone_id, 7)
    dates = [r["day"] for r in daily]
    revenues = [r["revenue"] for r in daily]
    chart = _revenue_chart(dates, revenues)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Back", callback_data=f"rd:stats:{clone_id}"))
    await cb.message.answer_photo(chart, caption="📈 Daily Revenue", reply_markup=kb.as_markup())  # type: ignore[union-attr]
    await cb.answer()
