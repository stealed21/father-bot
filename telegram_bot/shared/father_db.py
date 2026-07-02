"""Father-bot SQLite database helpers (father.db)."""
from __future__ import annotations

import aiosqlite

from config import FATHER_DB_PATH


# ── Schema ────────────────────────────────────────────────────────────────────

FATHER_SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS clones (
    clone_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    bot_token       TEXT    NOT NULL UNIQUE,
    bot_username    TEXT,
    owner_admin_id  INTEGER,
    status          TEXT    DEFAULT 'active',   -- active | paused | stopped
    process_id      INTEGER,
    created_at      TEXT    NOT NULL,
    total_users     INTEGER DEFAULT 0,
    total_revenue   REAL    DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS clone_channels (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    clone_id        INTEGER NOT NULL REFERENCES clones(clone_id),
    channel_id      TEXT    NOT NULL,
    channel_name    TEXT,
    added_at        TEXT    NOT NULL,
    status          TEXT    DEFAULT 'active'    -- active | paused
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_channel
    ON clone_channels(channel_id) WHERE status='active';

CREATE TABLE IF NOT EXISTS default_payment_methods (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    method_name     TEXT    NOT NULL,
    details         TEXT    NOT NULL,
    qr_file_id      TEXT,
    enabled         INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS default_content (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id         TEXT    NOT NULL,
    file_type       TEXT    NOT NULL,   -- photo | video | document
    caption         TEXT,
    order_idx       INTEGER DEFAULT 0,
    created_at      TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS default_packages (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    name                TEXT    NOT NULL,
    description         TEXT,
    price               REAL    NOT NULL,
    discount_percent    REAL    DEFAULT 0,
    duration_days       INTEGER DEFAULT 30,
    delivery_message    TEXT,
    order_idx           INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS settings (
    key     TEXT PRIMARY KEY,
    value   TEXT
);

-- Global order inbox for centralized approval routing
CREATE TABLE IF NOT EXISTS order_inbox (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    clone_id        INTEGER NOT NULL,
    clone_order_id  INTEGER NOT NULL,
    status          TEXT    DEFAULT 'pending',  -- pending | approved | rejected
    admin_msg_id    INTEGER,   -- message ID in father bot inbox
    created_at      TEXT    NOT NULL,
    processed_at    TEXT,
    processed_by    INTEGER
);
"""


async def init_father_db() -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.executescript(FATHER_SCHEMA)
        await db.commit()
        # Insert default settings if missing
        defaults = {
            "default_welcome_message": "👋 Welcome! You've been verified and granted access.",
            "default_shop_banner": "",
            "default_demo_link": "",
            "default_proof_channel_link": "",
        }
        for key, value in defaults.items():
            await db.execute(
                "INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", (key, value)
            )
        await db.commit()


async def get_setting(key: str) -> str | None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        async with db.execute("SELECT value FROM settings WHERE key=?", (key,)) as cur:
            row = await cur.fetchone()
            return row[0] if row else None


async def set_setting(key: str, value: str) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute(
            "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        await db.commit()


async def get_all_clones() -> list[dict]:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM clones ORDER BY created_at DESC") as cur:
            return [dict(r) for r in await cur.fetchall()]


async def get_clone(clone_id: int) -> dict | None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM clones WHERE clone_id=?", (clone_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def create_clone(
    bot_token: str,
    bot_username: str,
    owner_admin_id: int,
    created_at: str,
) -> int:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        cur = await db.execute(
            "INSERT INTO clones(bot_token, bot_username, owner_admin_id, status, created_at) "
            "VALUES(?,?,?,'active',?)",
            (bot_token, bot_username, owner_admin_id, created_at),
        )
        await db.commit()
        return cur.lastrowid  # type: ignore[return-value]


async def update_clone_pid(clone_id: int, pid: int) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute(
            "UPDATE clones SET process_id=? WHERE clone_id=?", (pid, clone_id)
        )
        await db.commit()


async def update_clone_status(clone_id: int, status: str) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute(
            "UPDATE clones SET status=? WHERE clone_id=?", (status, clone_id)
        )
        await db.commit()


async def update_clone_stats(clone_id: int, total_users: int, total_revenue: float) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute(
            "UPDATE clones SET total_users=?, total_revenue=? WHERE clone_id=?",
            (total_users, total_revenue, clone_id),
        )
        await db.commit()


# ── Channels ──────────────────────────────────────────────────────────────────

async def add_channel_to_clone(clone_id: int, channel_id: str, channel_name: str, added_at: str) -> int:
    """Insert a new active channel row. Returns the row id."""
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        cur = await db.execute(
            # columns:  clone_id, channel_id, channel_name, added_at, status
            "INSERT INTO clone_channels(clone_id, channel_id, channel_name, added_at, status) "
            "VALUES(?, ?, ?, ?, 'active')",
            (clone_id, channel_id, channel_name, added_at),
        )
        await db.commit()
        return cur.lastrowid  # type: ignore[return-value]


async def remove_channel_from_clone(channel_row_id: int) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute("DELETE FROM clone_channels WHERE id=?", (channel_row_id,))
        await db.commit()


async def pause_channel(channel_row_id: int) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute(
            "UPDATE clone_channels SET status='paused' WHERE id=?", (channel_row_id,)
        )
        await db.commit()


async def get_clone_channels(clone_id: int) -> list[dict]:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM clone_channels WHERE clone_id=? ORDER BY added_at", (clone_id,)
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def find_active_channel_owner(channel_id: str) -> dict | None:
    """Return the clone row that owns this channel in 'active' status, or None."""
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT c.*, cc.id as cc_id FROM clone_channels cc
               JOIN clones c ON c.clone_id=cc.clone_id
               WHERE cc.channel_id=? AND cc.status='active' AND c.status='active'""",
            (channel_id,),
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def find_duplicate_active_channels() -> list[tuple[str, list[dict]]]:
    """Return list of (channel_id, [clone_row, ...]) where multiple active clones share a channel."""
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT channel_id, COUNT(*) as cnt FROM clone_channels
               WHERE status='active'
               GROUP BY channel_id HAVING cnt > 1"""
        ) as cur:
            dups = await cur.fetchall()
    results: list[tuple[str, list[dict]]] = []
    for dup in dups:
        cid = dup["channel_id"]
        async with aiosqlite.connect(FATHER_DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """SELECT c.*, cc.id as cc_id, cc.added_at as ch_added_at
                   FROM clone_channels cc
                   JOIN clones c ON c.clone_id=cc.clone_id
                   WHERE cc.channel_id=? AND cc.status='active'
                   ORDER BY cc.added_at ASC""",
                (cid,),
            ) as cur:
                clones = [dict(r) for r in await cur.fetchall()]
        results.append((cid, clones))
    return results


# ── Default payment methods ───────────────────────────────────────────────────

async def get_default_payment_methods() -> list[dict]:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM default_payment_methods ORDER BY id") as cur:
            return [dict(r) for r in await cur.fetchall()]


async def add_default_payment_method(name: str, details: str, qr_file_id: str | None = None) -> int:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        cur = await db.execute(
            "INSERT INTO default_payment_methods(method_name,details,qr_file_id) VALUES(?,?,?)",
            (name, details, qr_file_id),
        )
        await db.commit()
        return cur.lastrowid  # type: ignore[return-value]


async def toggle_default_payment(method_id: int, enabled: bool) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute(
            "UPDATE default_payment_methods SET enabled=? WHERE id=?", (int(enabled), method_id)
        )
        await db.commit()


async def delete_default_payment(method_id: int) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute("DELETE FROM default_payment_methods WHERE id=?", (method_id,))
        await db.commit()


# ── Default content ───────────────────────────────────────────────────────────

async def get_default_content() -> list[dict]:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM default_content ORDER BY order_idx, id") as cur:
            return [dict(r) for r in await cur.fetchall()]


async def add_default_content(file_id: str, file_type: str, caption: str, order_idx: int, created_at: str) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute(
            "INSERT INTO default_content(file_id,file_type,caption,order_idx,created_at) VALUES(?,?,?,?,?)",
            (file_id, file_type, caption, order_idx, created_at),
        )
        await db.commit()


async def delete_default_content(content_id: int) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute("DELETE FROM default_content WHERE id=?", (content_id,))
        await db.commit()


# ── Default packages ──────────────────────────────────────────────────────────

async def get_default_packages() -> list[dict]:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM default_packages ORDER BY order_idx, id") as cur:
            return [dict(r) for r in await cur.fetchall()]


async def add_default_package(name: str, description: str, price: float, discount_pct: float,
                               duration: int, delivery_msg: str, order_idx: int) -> int:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        cur = await db.execute(
            "INSERT INTO default_packages(name,description,price,discount_percent,duration_days,"
            "delivery_message,order_idx) VALUES(?,?,?,?,?,?,?)",
            (name, description, price, discount_pct, duration, delivery_msg, order_idx),
        )
        await db.commit()
        return cur.lastrowid  # type: ignore[return-value]


async def delete_default_package(pkg_id: int) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute("DELETE FROM default_packages WHERE id=?", (pkg_id,))
        await db.commit()


# ── Order inbox ───────────────────────────────────────────────────────────────

async def insert_order_inbox(clone_id: int, clone_order_id: int, created_at: str) -> int:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        cur = await db.execute(
            "INSERT INTO order_inbox(clone_id,clone_order_id,status,created_at) VALUES(?,?,'pending',?)",
            (clone_id, clone_order_id, created_at),
        )
        await db.commit()
        return cur.lastrowid  # type: ignore[return-value]


async def set_inbox_admin_msg(inbox_id: int, admin_msg_id: int) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute(
            "UPDATE order_inbox SET admin_msg_id=? WHERE id=?", (admin_msg_id, inbox_id)
        )
        await db.commit()


async def resolve_inbox_order(inbox_id: int, status: str, processed_by: int, processed_at: str) -> None:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        await db.execute(
            "UPDATE order_inbox SET status=?,processed_by=?,processed_at=? WHERE id=?",
            (status, processed_by, processed_at, inbox_id),
        )
        await db.commit()


async def get_pending_inbox_orders() -> list[dict]:
    async with aiosqlite.connect(FATHER_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM order_inbox WHERE status='pending' ORDER BY created_at"
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]
