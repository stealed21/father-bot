"""
clone_manager.py — Spawn, stop, restart and health-check clone processes.

Called by the father bot on startup and whenever an admin creates/stops a clone.
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
from typing import TYPE_CHECKING

from shared.father_db import (
    find_duplicate_active_channels,
    get_all_clones,
    pause_channel,
    update_clone_pid,
    update_clone_status,
)
from shared.utils import utcnow_str

if TYPE_CHECKING:
    from aiogram import Bot

_BASE = os.path.dirname(os.path.abspath(__file__))
_RUNNER = os.path.join(_BASE, "clone_runner.py")


def _python() -> str:
    return sys.executable


# ── Process management ────────────────────────────────────────────────────────

def spawn_clone(clone_id: int) -> int:
    """Start clone_runner.py for the given clone_id. Returns the PID."""
    proc = subprocess.Popen(
        [_python(), _RUNNER, f"--clone_id={clone_id}"],
        cwd=_BASE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    return proc.pid


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def stop_clone(pid: int) -> None:
    if pid and _pid_alive(pid):
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


def restart_clone(clone_id: int, old_pid: int | None) -> int:
    if old_pid:
        stop_clone(old_pid)
    return spawn_clone(clone_id)


# ── Startup health check ───────────────────────────────────────────────────────

async def health_check(father_bot: "Bot | None" = None, super_admin_ids: list[int] | None = None) -> None:
    """
    Called on father-bot startup:
    1. Respawn any 'active' clone whose process died.
    2. Detect & auto-resolve duplicate active channel assignments.
    """
    clones = await get_all_clones()
    for clone in clones:
        if clone["status"] != "active":
            continue
        pid = clone.get("process_id")
        if not pid or not _pid_alive(pid):
            new_pid = spawn_clone(clone["clone_id"])
            await update_clone_pid(clone["clone_id"], new_pid)

    # Detect duplicate active channels
    duplicates = await find_duplicate_active_channels()
    for channel_id, clone_list in duplicates:
        # Keep most recently added, pause older ones
        to_pause = clone_list[:-1]  # all but last (most recent)
        for c in to_pause:
            await pause_channel(c["cc_id"])
            # Stop the clone if its only channel is now paused — crude but safe
            # (a more sophisticated approach would reload its channel list)
            if c.get("process_id") and _pid_alive(c["process_id"]):
                stop_clone(c["process_id"])
                await update_clone_status(c["clone_id"], "paused")

        if father_bot and super_admin_ids:
            names = "  |  ".join(
                f"🤖 @{c.get('bot_username','?')}" for c in clone_list
            )
            alert = (
                f"🚨 <b>Conflict Detected</b>\n"
                f"{len(clone_list)} active clones were linked to the same channel: "
                f"<code>{channel_id}</code>\n"
                f"{names}\n"
                f"Resolved automatically — paused the older clone(s)."
            )
            for admin_id in super_admin_ids:
                try:
                    await father_bot.send_message(admin_id, alert, parse_mode="HTML")
                except Exception:
                    pass


# ── Reload signal ─────────────────────────────────────────────────────────────

def reload_clone_channels(pid: int) -> None:
    """Send SIGUSR1 to a clone process so it reloads its channel list without restart."""
    if pid and _pid_alive(pid):
        try:
            os.kill(pid, signal.SIGUSR1)
        except ProcessLookupError:
            pass


# ── Convenience wrappers (async, store new PID) ───────────────────────────────

async def async_spawn_clone(clone_id: int) -> int:
    pid = spawn_clone(clone_id)
    await update_clone_pid(clone_id, pid)
    return pid


async def async_stop_clone(clone_id: int, pid: int | None) -> None:
    if pid:
        stop_clone(pid)
    await update_clone_status(clone_id, "paused")
    await update_clone_pid(clone_id, 0)


async def async_restart_clone(clone_id: int, old_pid: int | None) -> int:
    new_pid = restart_clone(clone_id, old_pid)
    await update_clone_pid(clone_id, new_pid)
    await update_clone_status(clone_id, "active")
    return new_pid
