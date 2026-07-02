"""Small bridge to let aiogram clone handlers ask the Pyrogram userbot to approve join requests."""
from __future__ import annotations

from pyrogram import Client

_pyrogram_client: Client | None = None


def set_pyrogram_client(client: Client | None) -> None:
    """Called by clone_runner once the Pyrogram userbot is started."""
    global _pyrogram_client
    _pyrogram_client = client


def get_pyrogram_client() -> Client | None:
    return _pyrogram_client


async def approve_join_request(channel_id: str | int, user_id: int) -> bool:
    """Approve a pending chat join request using the running Pyrogram userbot."""
    client = _pyrogram_client
    if not client:
        return False
    try:
        await client.approve_chat_join_request(channel_id, user_id)
        return True
    except Exception:
        return False
