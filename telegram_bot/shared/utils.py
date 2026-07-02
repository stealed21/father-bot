"""Shared utility helpers."""
from __future__ import annotations

import hashlib
import io
import random
import string
from datetime import datetime, timezone

import qrcode
from aiogram.types import BufferedInputFile


# ── Order numbering ──────────────────────────────────────────────────────────

def generate_order_num(seq: int) -> str:
    """Return human-readable order number like A1029."""
    prefix = chr(ord("A") + (seq // 1000) % 26)
    return f"{prefix}{seq % 1000:04d}"


# ── Referral codes ───────────────────────────────────────────────────────────

def generate_referral_code(user_id: int) -> str:
    h = hashlib.md5(str(user_id).encode()).hexdigest()[:6].upper()
    return f"REF{h}"


# ── Coupon codes ─────────────────────────────────────────────────────────────

def random_coupon_code(length: int = 8) -> str:
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=length))


# ── QR code generation ───────────────────────────────────────────────────────

def make_upi_qr(upi_id: str, amount: float, name: str = "Shop") -> BufferedInputFile:
    upi_uri = f"upi://pay?pa={upi_id}&pn={name}&am={amount:.2f}&cu=INR"
    img = qrcode.make(upi_uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return BufferedInputFile(buf.read(), filename="qr.png")


# ── Time helpers ─────────────────────────────────────────────────────────────

def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def utcnow_str() -> str:
    return utcnow().isoformat()


def fmt_dt(dt_str: str | None) -> str:
    if not dt_str:
        return "—"
    try:
        dt = datetime.fromisoformat(dt_str)
        return dt.strftime("%d %b %Y %H:%M UTC")
    except Exception:
        return dt_str


# ── Discount line helper ──────────────────────────────────────────────────────

def discount_line(price: float, discount_pct: float) -> str:
    if not discount_pct:
        return ""
    original = price / (1 - discount_pct / 100)
    return f"  ~~₹{original:.0f}~~\n🔥 {discount_pct:.0f}% OFF"


# ── Text helpers ──────────────────────────────────────────────────────────────

def bold(text: str) -> str:
    return f"*{text}*"


def code(text: str) -> str:
    return f"`{text}`"


def escape_md(text: str) -> str:
    """Minimal MarkdownV2 escaping for user-supplied strings."""
    for ch in r"\_*[]()~`>#+-=|{}.!":
        text = text.replace(ch, f"\\{ch}")
    return text


# ── Validate Telegram t.me link ───────────────────────────────────────────────

def is_valid_tme_link(url: str) -> bool:
    url = url.strip()
    return url.startswith("https://t.me/") or url.startswith("t.me/")


# ── Paginate lists ────────────────────────────────────────────────────────────

def paginate(items: list, page: int, per_page: int = 8) -> tuple[list, int, int]:
    """Return (page_items, total_pages, current_page)."""
    total = len(items)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    start = page * per_page
    return items[start : start + per_page], total_pages, page
