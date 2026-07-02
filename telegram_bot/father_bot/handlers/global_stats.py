"""Father bot — global stats across all clones."""
from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from aiogram import F, Router
from aiogram.types import BufferedInputFile, CallbackQuery, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import SUPER_ADMIN_IDS
from shared.database import (
    count_users,
    daily_revenue_last_n,
    total_revenue,
)
from shared.father_db import get_all_clones
from shared.utils import fmt_dt

router = Router()


def _is_admin(uid: int) -> bool:
    return uid in SUPER_ADMIN_IDS


def _back_kb() -> InlineKeyboardBuilder:
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Back", callback_data="father:menu"))
    return kb


def _revenue_chart(dates: list[str], revenues: list[float], title: str) -> BufferedInputFile:
    fig, ax = plt.subplots(figsize=(8, 3.5))
    if dates:
        ax.bar(dates, revenues, color="#4F8EF7")
        ax.set_title(title, fontsize=12, fontweight="bold")
        ax.set_ylabel("Revenue (₹)")
        plt.xticks(rotation=30, ha="right", fontsize=8)
    else:
        ax.text(0.5, 0.5, "No data yet", ha="center", va="center", transform=ax.transAxes)
    plt.tight_layout()
    buf = io.BytesIO()
    plt.savefig(buf, format="PNG", dpi=120)
    plt.close(fig)
    buf.seek(0)
    return BufferedInputFile(buf.read(), filename="stats.png")


@router.callback_query(F.data == "father:global_stats")
async def cb_global_stats(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return await cb.answer("⛔", show_alert=True)
    await cb.answer("Loading stats…")

    clones = await get_all_clones()
    total_users_all = 0
    total_rev_all = 0.0
    best_clone = None
    best_rev = -1.0
    agg_days: dict[str, float] = {}

    for c in clones:
        cid = c["clone_id"]
        try:
            u = await count_users(cid)
            r = await total_revenue(cid)
            daily = await daily_revenue_last_n(cid, 7)
            for row in daily:
                agg_days[row["day"]] = agg_days.get(row["day"], 0) + row["revenue"]
        except Exception:
            u, r = 0, 0.0
        total_users_all += u
        total_rev_all += r
        if r > best_rev:
            best_rev = r
            best_clone = c

    active_count = sum(1 for c in clones if c["status"] == "active")
    best_name = f"@{best_clone['bot_username']}" if best_clone else "—"

    text = (
        "<b>📊 Global Stats</b>\n\n"
        f"🤖 Total clones: <b>{len(clones)}</b>  ({active_count} active)\n"
        f"👥 Total users: <b>{total_users_all}</b>\n"
        f"💰 Total revenue: <b>₹{total_rev_all:,.0f}</b>\n"
        f"🏆 Best performer: <b>{best_name}</b> (₹{best_rev:,.0f})\n\n"
        "📈 Revenue chart — last 7 days across all clones:"
    )

    sorted_days = sorted(agg_days.keys())
    revenues = [agg_days[d] for d in sorted_days]
    chart = _revenue_chart(sorted_days, revenues, "Global Revenue — Last 7 Days")

    await cb.message.answer_photo(  # type: ignore[union-attr]
        chart,
        caption=text,
        reply_markup=_back_kb().as_markup(),
    )
    # Delete the previous menu message
    try:
        await cb.message.delete()  # type: ignore[union-attr]
    except Exception:
        pass
