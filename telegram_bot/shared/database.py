"""Per-clone SQLite database helpers (data/clones/<id>/shop.db)."""
from __future__ import annotations

import os

import aiosqlite

from config import CLONES_DIR


CLONE_SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS users (
    user_id             INTEGER PRIMARY KEY,
    username            TEXT,
    first_name          TEXT,
    joined_channel_id   TEXT,
    join_date           TEXT,
    is_verified         INTEGER DEFAULT 0,
    language            TEXT    DEFAULT 'en',
    referral_code       TEXT    UNIQUE,
    referred_by         TEXT,
    demo_clicked_at     TEXT,
    last_content_sent   TEXT,
    is_kicked           INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS orders (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    order_num           TEXT    NOT NULL UNIQUE,
    user_id             INTEGER NOT NULL,
    package_id          INTEGER NOT NULL,
    method              TEXT    NOT NULL,
    utr                 TEXT    NOT NULL UNIQUE,
    screenshot_file_id  TEXT,
    status              TEXT    DEFAULT 'pending',  -- pending | approved | rejected
    amount              REAL    NOT NULL,
    coupon_code         TEXT,
    discount_amount     REAL    DEFAULT 0,
    channel_id          TEXT,
    delivery_message    TEXT,
    reject_reason       TEXT,
    rating              INTEGER,
    inbox_id            INTEGER,
    created_at          TEXT    NOT NULL,
    approved_at         TEXT
);

CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);

CREATE TABLE IF NOT EXISTS packages (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    name                TEXT    NOT NULL,
    description         TEXT,
    price               REAL    NOT NULL,
    discount_percent    REAL    DEFAULT 0,
    duration_days       INTEGER DEFAULT 30,
    delivery_message    TEXT,
    order_idx           INTEGER DEFAULT 0,
    is_active           INTEGER DEFAULT 1,
    inherited           INTEGER DEFAULT 1   -- 1=from father defaults
);

CREATE TABLE IF NOT EXISTS payment_methods (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    method_name     TEXT    NOT NULL,
    details         TEXT    NOT NULL,
    qr_file_id      TEXT,
    enabled         INTEGER DEFAULT 1,
    inherited       INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS content (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id     TEXT    NOT NULL,
    file_type   TEXT    NOT NULL,
    caption     TEXT,
    order_idx   INTEGER DEFAULT 0,
    inherited   INTEGER DEFAULT 1,
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS coupons (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT    NOT NULL UNIQUE,
    discount_type   TEXT    NOT NULL,   -- flat | percent
    discount_value  REAL    NOT NULL,
    usage_limit     INTEGER DEFAULT 0,  -- 0 = unlimited
    used_count      INTEGER DEFAULT 0,
    expiry_at       TEXT,
    is_active       INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS referrals (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    referrer_id     INTEGER NOT NULL,
    referee_id      INTEGER NOT NULL UNIQUE,
    reward_given    INTEGER DEFAULT 0,
    created_at      TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS nudge_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    nudge_type  TEXT    NOT NULL,   -- demo | cart
    sent_at     TEXT    NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_nudge ON nudge_log(user_id, nudge_type);

CREATE TABLE IF NOT EXISTS settings (
    key     TEXT PRIMARY KEY,
    value   TEXT
);
"""


def clone_db_path(clone_id: int) -> str:
    d = os.path.join(CLONES_DIR, str(clone_id))
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "shop.db")


async def init_clone_db(clone_id: int) -> None:
    path = clone_db_path(clone_id)
    async with aiosqlite.connect(path) as db:
        await db.executescript(CLONE_SCHEMA)
        await db.commit()


async def _db(clone_id: int) -> aiosqlite.Connection:
    """Open and return an aiosqlite connection (caller must close/use as ctx mgr)."""
    return aiosqlite.connect(clone_db_path(clone_id))


# ── Settings ──────────────────────────────────────────────────────────────────

async def get_clone_setting(clone_id: int, key: str, default: str = "") -> str:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        async with db.execute("SELECT value FROM settings WHERE key=?", (key,)) as cur:
            row = await cur.fetchone()
            return row[0] if row else default


async def set_clone_setting(clone_id: int, key: str, value: str) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        await db.commit()


async def get_all_clone_settings(clone_id: int) -> dict[str, str]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT key, value FROM settings") as cur:
            return {r["key"]: r["value"] for r in await cur.fetchall()}


# ── Users ─────────────────────────────────────────────────────────────────────

async def upsert_user(clone_id: int, user_id: int, username: str | None,
                      first_name: str | None, channel_id: str | None,
                      join_date: str, referral_code: str,
                      referred_by: str | None = None) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            """INSERT INTO users(user_id,username,first_name,joined_channel_id,join_date,
               is_verified,referral_code,referred_by)
               VALUES(?,?,?,?,?,1,?,?)
               ON CONFLICT(user_id) DO UPDATE SET
               username=excluded.username, first_name=excluded.first_name,
               is_verified=1""",
            (user_id, username, first_name, channel_id, join_date, referral_code, referred_by),
        )
        await db.commit()


async def get_user(clone_id: int, user_id: int) -> dict | None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def set_user_language(clone_id: int, user_id: int, lang: str) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute("UPDATE users SET language=? WHERE user_id=?", (lang, user_id))
        await db.commit()


async def set_demo_clicked(clone_id: int, user_id: int, ts: str) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute("UPDATE users SET demo_clicked_at=? WHERE user_id=?", (ts, user_id))
        await db.commit()


async def get_all_verified_users(clone_id: int) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM users WHERE is_verified=1 AND is_kicked=0"
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def get_paying_users(clone_id: int) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT DISTINCT u.* FROM users u
               JOIN orders o ON o.user_id=u.user_id
               WHERE o.status='approved' AND u.is_kicked=0"""
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def count_users(clone_id: int) -> int:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        async with db.execute("SELECT COUNT(*) FROM users WHERE is_verified=1") as cur:
            return (await cur.fetchone())[0]  # type: ignore


async def update_last_content_sent(clone_id: int, user_id: int, ts: str) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute("UPDATE users SET last_content_sent=? WHERE user_id=?", (ts, user_id))
        await db.commit()


# ── Packages ──────────────────────────────────────────────────────────────────

async def get_packages(clone_id: int) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM packages WHERE is_active=1 ORDER BY order_idx, id"
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def get_package(clone_id: int, pkg_id: int) -> dict | None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM packages WHERE id=?", (pkg_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def add_package(clone_id: int, name: str, description: str, price: float,
                      discount_pct: float, duration: int, delivery_msg: str,
                      order_idx: int, inherited: int = 0) -> int:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        cur = await db.execute(
            "INSERT INTO packages(name,description,price,discount_percent,duration_days,"
            "delivery_message,order_idx,inherited) VALUES(?,?,?,?,?,?,?,?)",
            (name, description, price, discount_pct, duration, delivery_msg, order_idx, inherited),
        )
        await db.commit()
        return cur.lastrowid  # type: ignore[return-value]


async def update_package(clone_id: int, pkg_id: int, **fields: object) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k}=?" for k in fields)
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            f"UPDATE packages SET {cols}, inherited=0 WHERE id=?",
            (*fields.values(), pkg_id),
        )
        await db.commit()


async def delete_package(clone_id: int, pkg_id: int) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute("UPDATE packages SET is_active=0 WHERE id=?", (pkg_id,))
        await db.commit()


async def move_package(clone_id: int, pkg_id: int, direction: int) -> None:
    """Swap order_idx with adjacent package."""
    pkgs = await get_packages(clone_id)
    ids = [p["id"] for p in pkgs]
    if pkg_id not in ids:
        return
    idx = ids.index(pkg_id)
    swap_idx = idx + direction
    if swap_idx < 0 or swap_idx >= len(ids):
        return
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "UPDATE packages SET order_idx=? WHERE id=?", (swap_idx, pkg_id)
        )
        await db.execute(
            "UPDATE packages SET order_idx=? WHERE id=?", (idx, ids[swap_idx])
        )
        await db.commit()


# ── Payment methods ───────────────────────────────────────────────────────────

async def get_payment_methods(clone_id: int, enabled_only: bool = False) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        q = "SELECT * FROM payment_methods"
        if enabled_only:
            q += " WHERE enabled=1"
        q += " ORDER BY id"
        async with db.execute(q) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def add_payment_method(clone_id: int, name: str, details: str,
                              qr_file_id: str | None, inherited: int = 0) -> int:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        cur = await db.execute(
            "INSERT INTO payment_methods(method_name,details,qr_file_id,inherited) VALUES(?,?,?,?)",
            (name, details, qr_file_id, inherited),
        )
        await db.commit()
        return cur.lastrowid  # type: ignore[return-value]


async def toggle_payment_method(clone_id: int, method_id: int, enabled: bool) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "UPDATE payment_methods SET enabled=?, inherited=0 WHERE id=?",
            (int(enabled), method_id),
        )
        await db.commit()


async def update_payment_method(clone_id: int, method_id: int, **fields: object) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k}=?" for k in fields)
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            f"UPDATE payment_methods SET {cols}, inherited=0 WHERE id=?",
            (*fields.values(), method_id),
        )
        await db.commit()


async def delete_payment_method(clone_id: int, method_id: int) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute("DELETE FROM payment_methods WHERE id=?", (method_id,))
        await db.commit()


# ── Content ───────────────────────────────────────────────────────────────────

async def get_content(clone_id: int) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM content ORDER BY order_idx, id"
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def add_content(clone_id: int, file_id: str, file_type: str, caption: str,
                      order_idx: int, created_at: str, inherited: int = 0) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "INSERT INTO content(file_id,file_type,caption,order_idx,created_at,inherited) "
            "VALUES(?,?,?,?,?,?)",
            (file_id, file_type, caption, order_idx, created_at, inherited),
        )
        await db.commit()


async def delete_content(clone_id: int, content_id: int) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute("DELETE FROM content WHERE id=?", (content_id,))
        await db.commit()


async def count_content(clone_id: int) -> int:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        async with db.execute("SELECT COUNT(*) FROM content") as cur:
            return (await cur.fetchone())[0]  # type: ignore


# ── Orders ────────────────────────────────────────────────────────────────────

async def create_order(clone_id: int, order_num: str, user_id: int, package_id: int,
                       method: str, utr: str, screenshot_file_id: str, amount: float,
                       channel_id: str | None, delivery_message: str | None,
                       coupon_code: str | None, discount_amount: float,
                       created_at: str, inbox_id: int) -> int:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        cur = await db.execute(
            """INSERT INTO orders(order_num,user_id,package_id,method,utr,screenshot_file_id,
               amount,channel_id,delivery_message,coupon_code,discount_amount,created_at,inbox_id)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (order_num, user_id, package_id, method, utr, screenshot_file_id, amount,
             channel_id, delivery_message, coupon_code, discount_amount, created_at, inbox_id),
        )
        await db.commit()
        return cur.lastrowid  # type: ignore[return-value]


async def get_order(clone_id: int, order_id: int) -> dict | None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM orders WHERE id=?", (order_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def get_order_by_inbox(clone_id: int, inbox_id: int) -> dict | None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM orders WHERE inbox_id=?", (inbox_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def approve_order(clone_id: int, order_id: int, delivery_msg: str, approved_at: str) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "UPDATE orders SET status='approved',delivery_message=?,approved_at=? WHERE id=?",
            (delivery_msg, approved_at, order_id),
        )
        await db.commit()


async def reject_order(clone_id: int, order_id: int, reason: str) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "UPDATE orders SET status='rejected',reject_reason=? WHERE id=?",
            (reason, order_id),
        )
        await db.commit()


async def utr_exists(clone_id: int, utr: str) -> bool:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        async with db.execute("SELECT 1 FROM orders WHERE utr=?", (utr,)) as cur:
            return await cur.fetchone() is not None


async def get_user_orders(clone_id: int, user_id: int) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC", (user_id,)
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def get_pending_orders(clone_id: int) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM orders WHERE status='pending' ORDER BY created_at"
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def count_recent_purchases(clone_id: int, hours: int = 24) -> int:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        async with db.execute(
            """SELECT COUNT(*) FROM orders WHERE status='approved'
               AND created_at >= datetime('now',?)""",
            (f"-{hours} hours",),
        ) as cur:
            return (await cur.fetchone())[0]  # type: ignore


async def total_revenue(clone_id: int) -> float:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        async with db.execute(
            "SELECT COALESCE(SUM(amount),0) FROM orders WHERE status='approved'"
        ) as cur:
            return (await cur.fetchone())[0]  # type: ignore


async def revenue_by_method(clone_id: int) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT method, COALESCE(SUM(amount),0) as total
               FROM orders WHERE status='approved' GROUP BY method"""
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def revenue_by_channel(clone_id: int) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT COALESCE(channel_id,'Direct') as channel,
               COUNT(*) as orders, COALESCE(SUM(amount),0) as revenue
               FROM orders WHERE status='approved' GROUP BY channel_id"""
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def daily_revenue_last_n(clone_id: int, days: int = 7) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT date(created_at) as day, COALESCE(SUM(amount),0) as revenue
               FROM orders WHERE status='approved'
               AND created_at >= datetime('now',?)
               GROUP BY day ORDER BY day""",
            (f"-{days} days",),
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def save_rating(clone_id: int, order_id: int, rating: int) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute("UPDATE orders SET rating=? WHERE id=?", (rating, order_id))
        await db.commit()


async def get_next_order_seq(clone_id: int) -> int:
    """Return a globally unique, monotonically increasing order sequence number.

    Uses the autoincrement rowid of a dedicated counter table to avoid the
    COUNT(*) race condition when concurrent submissions arrive simultaneously.
    """
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        # Ensure counter table exists (idempotent)
        await db.execute(
            "CREATE TABLE IF NOT EXISTS _order_seq (id INTEGER PRIMARY KEY AUTOINCREMENT)"
        )
        cur = await db.execute("INSERT INTO _order_seq DEFAULT VALUES")
        seq = cur.lastrowid
        await db.commit()
        # Prune old rows to keep the table tiny (keep only the last 100)
        await db.execute(
            "DELETE FROM _order_seq WHERE id <= (SELECT MAX(id) - 100 FROM _order_seq)"
        )
        await db.commit()
        return seq  # type: ignore[return-value]


# ── Coupons ───────────────────────────────────────────────────────────────────

async def get_coupon(clone_id: int, code: str) -> dict | None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT * FROM coupons WHERE code=? AND is_active=1
               AND (usage_limit=0 OR used_count < usage_limit)
               AND (expiry_at IS NULL OR expiry_at > datetime('now'))""",
            (code.upper(),),
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def use_coupon(clone_id: int, coupon_id: int) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "UPDATE coupons SET used_count=used_count+1 WHERE id=?", (coupon_id,)
        )
        await db.commit()


async def add_coupon(clone_id: int, code: str, discount_type: str, discount_value: float,
                     usage_limit: int, expiry_at: str | None) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "INSERT INTO coupons(code,discount_type,discount_value,usage_limit,expiry_at) "
            "VALUES(?,?,?,?,?)",
            (code.upper(), discount_type, discount_value, usage_limit, expiry_at),
        )
        await db.commit()


async def get_all_coupons(clone_id: int) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM coupons ORDER BY id DESC") as cur:
            return [dict(r) for r in await cur.fetchall()]


async def toggle_coupon(clone_id: int, coupon_id: int, active: bool) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "UPDATE coupons SET is_active=? WHERE id=?", (int(active), coupon_id)
        )
        await db.commit()


# ── Referrals ─────────────────────────────────────────────────────────────────

async def add_referral(clone_id: int, referrer_id: int, referee_id: int, created_at: str) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "INSERT OR IGNORE INTO referrals(referrer_id,referee_id,created_at) VALUES(?,?,?)",
            (referrer_id, referee_id, created_at),
        )
        await db.commit()


async def get_referral_count(clone_id: int, referrer_id: int) -> int:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (referrer_id,)
        ) as cur:
            return (await cur.fetchone())[0]  # type: ignore


async def get_referral_leaderboard(clone_id: int, limit: int = 10) -> list[dict]:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT r.referrer_id, u.username, COUNT(*) as refs
               FROM referrals r LEFT JOIN users u ON u.user_id=r.referrer_id
               GROUP BY r.referrer_id ORDER BY refs DESC LIMIT ?""",
            (limit,),
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def mark_reward_given(clone_id: int, referrer_id: int, referee_id: int) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "UPDATE referrals SET reward_given=1 WHERE referrer_id=? AND referee_id=?",
            (referrer_id, referee_id),
        )
        await db.commit()


# ── Nudge log ─────────────────────────────────────────────────────────────────

async def has_nudge(clone_id: int, user_id: int, nudge_type: str) -> bool:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        async with db.execute(
            "SELECT 1 FROM nudge_log WHERE user_id=? AND nudge_type=?",
            (user_id, nudge_type),
        ) as cur:
            return await cur.fetchone() is not None


async def record_nudge(clone_id: int, user_id: int, nudge_type: str, sent_at: str) -> None:
    async with aiosqlite.connect(clone_db_path(clone_id)) as db:
        await db.execute(
            "INSERT OR IGNORE INTO nudge_log(user_id,nudge_type,sent_at) VALUES(?,?,?)",
            (user_id, nudge_type, sent_at),
        )
        await db.commit()


# ── Copy father defaults into a new clone DB ──────────────────────────────────

async def seed_clone_from_defaults(
    clone_id: int,
    default_packages: list[dict],
    default_payments: list[dict],
    default_content: list[dict],
    settings_map: dict[str, str],
) -> None:
    """Populate a freshly created clone DB with father defaults."""
    from shared.utils import utcnow_str

    now = utcnow_str()
    # Settings
    for key, value in settings_map.items():
        await set_clone_setting(clone_id, key, value)

    # Packages
    for i, p in enumerate(default_packages):
        await add_package(
            clone_id,
            p["name"],
            p.get("description", ""),
            p["price"],
            p.get("discount_percent", 0),
            p.get("duration_days", 30),
            p.get("delivery_message", ""),
            i,
            inherited=1,
        )

    # Payment methods
    for pm in default_payments:
        await add_payment_method(
            clone_id,
            pm["method_name"],
            pm["details"],
            pm.get("qr_file_id"),
            inherited=1,
        )

    # Content
    for i, c in enumerate(default_content):
        await add_content(
            clone_id,
            c["file_id"],
            c["file_type"],
            c.get("caption", ""),
            i,
            c.get("created_at", now),
            inherited=1,
        )
