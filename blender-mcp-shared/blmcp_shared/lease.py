"""
Cross-process lease on the single interactive Blender instance.

Every agent session launches its own copy of this MCP server (stdio), and
subagents inside one session share a copy.  So the lock lives in a JSON state
file guarded by ``fcntl.flock``, and each holder is identified by a
``lease_id`` that the agent passes to every live-Blender tool call.

State file layout::

    {
      "holder": {lease_id, agent, waiter_id, pid, blend_file, acquired_at, last_used} | null,
      "queue":  [{waiter_id, agent, pid, enqueued_at, last_poll}, ...],
      "paused": {reason, since} | null
    }
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import time
import uuid
from collections.abc import Iterator
from typing import Any


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


STATE_DIR = os.path.expanduser(os.environ.get("BLENDER_MCP_SHARED_DIR", "~/.blender-mcp-shared"))
STATE_FILE = os.path.join(STATE_DIR, "state.json")
LOCK_FILE = os.path.join(STATE_DIR, "state.lock")
RECOVERY_DIR = os.path.join(STATE_DIR, "recovery")

# A lease ends when its holder makes no live-Blender call for this long...
IDLE_TIMEOUT = _env_float("BLENDER_MCP_IDLE_TIMEOUT", 180.0)
# ...or when it has been held this long in total, whichever comes first.
MAX_HOLD = _env_float("BLENDER_MCP_MAX_HOLD", 900.0)
# A queued agent keeps its place this long after its last wait call returns.
WAITER_GRACE = _env_float("BLENDER_MCP_WAITER_GRACE", 120.0)


class LeaseError(RuntimeError):
    """The caller does not (or no longer) hold the Blender lease."""


@contextlib.contextmanager
def locked_state() -> Iterator[dict[str, Any]]:
    """Exclusive read-modify-write access to the shared state."""
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(LOCK_FILE, "a+", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh, fcntl.LOCK_EX)
        try:
            try:
                with open(STATE_FILE, encoding="utf-8") as fh:
                    state = json.load(fh)
            except (FileNotFoundError, json.JSONDecodeError):
                state = {}
            state.setdefault("holder", None)
            state.setdefault("queue", [])
            state.setdefault("paused", None)
            _expire(state, time.time())
            yield state
            tmp = STATE_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(state, fh, indent=1)
            os.replace(tmp, STATE_FILE)
        finally:
            fcntl.flock(lock_fh, fcntl.LOCK_UN)


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def holder_expiry_reason(holder: dict[str, Any], now: float) -> str | None:
    if now - holder["last_used"] > IDLE_TIMEOUT:
        return "idle for over {:.0f}s".format(IDLE_TIMEOUT)
    if now - holder["acquired_at"] > MAX_HOLD:
        return "held for over {:.0f}s (max hold)".format(MAX_HOLD)
    if not _pid_alive(int(holder.get("pid", 0))):
        return "holder's MCP server process exited"
    return None


def _expire(state: dict[str, Any], now: float) -> None:
    holder = state["holder"]
    if holder is not None:
        reason = holder_expiry_reason(holder, now)
        if reason is not None:
            state["last_expired"] = {"lease_id": holder["lease_id"], "agent": holder["agent"],
                                     "reason": reason, "at": now}
            state["holder"] = None
    state["queue"] = [
        w for w in state["queue"]
        if now - w["last_poll"] <= WAITER_GRACE and _pid_alive(int(w.get("pid", 0)))
    ]


def waiter_id_for(agent: str) -> str:
    return "{:s}#{:d}".format(agent, os.getpid())


def try_acquire(agent: str, blend_file: str) -> dict[str, Any]:
    """
    One non-blocking attempt.  Returns ``{"granted": True, "holder": ...}``
    or ``{"granted": False, ...busy info}`` and keeps the caller's queue place.
    """
    now = time.time()
    wid = waiter_id_for(agent)
    with locked_state() as state:
        holder = state["holder"]
        # Same agent asking again while it already holds the lease: hand it back.
        if holder is not None and holder["waiter_id"] == wid:
            holder["last_used"] = now
            if blend_file:
                holder["blend_file"] = blend_file
            return {"granted": True, "holder": dict(holder), "reused": True}

        queue = state["queue"]
        mine = next((w for w in queue if w["waiter_id"] == wid), None)
        if mine is None:
            mine = {"waiter_id": wid, "agent": agent, "pid": os.getpid(), "enqueued_at": now}
            queue.append(mine)
        mine["last_poll"] = now

        if state["paused"] is None and holder is None and queue[0]["waiter_id"] == wid:
            queue.pop(0)
            holder = {
                "lease_id": uuid.uuid4().hex[:12],
                "agent": agent,
                "waiter_id": wid,
                "pid": os.getpid(),
                "blend_file": blend_file,
                "acquired_at": now,
                "last_used": now,
            }
            state["holder"] = holder
            return {"granted": True, "holder": dict(holder), "reused": False}

        return {
            "granted": False,
            "position": 1 + next(i for i, w in enumerate(queue) if w["waiter_id"] == wid),
            "queue_length": len(queue),
            **describe(state, now),
        }


def touch(lease_id: str) -> dict[str, Any]:
    """Validate *lease_id* for a live-Blender call and refresh its idle timer."""
    now = time.time()
    with locked_state() as state:
        holder = state["holder"]
        if state["paused"] is not None:
            raise LeaseError(
                "Blender is paused by the user ({:s}). Do not use live Blender tools; "
                "keep working with the *_for_cli tools, or call blender_acquire to wait "
                "until the user resumes.".format(state["paused"].get("reason") or "no reason given"))
        if not lease_id:
            raise LeaseError(_busy_text(state, now, "No lease_id given."))
        if holder is None or holder["lease_id"] != lease_id:
            last = state.get("last_expired") or {}
            why = ""
            if last.get("lease_id") == lease_id:
                why = " Your lease expired: {:s}.".format(last.get("reason", "unknown"))
            raise LeaseError(_busy_text(state, now, "lease_id {!r} is not the active lease.{:s}".format(lease_id, why)))
        holder["last_used"] = now
        return dict(holder)


def release(lease_id: str) -> dict[str, Any] | None:
    """Release *lease_id*.  Returns the released holder, or None if it was not active."""
    with locked_state() as state:
        holder = state["holder"]
        if holder is None or holder["lease_id"] != lease_id:
            return None
        state["holder"] = None
        return holder


def force_release() -> dict[str, Any] | None:
    with locked_state() as state:
        holder = state["holder"]
        state["holder"] = None
        return holder


def set_paused(reason: str | None) -> None:
    with locked_state() as state:
        state["paused"] = None if reason is None else {"reason": reason, "since": time.time()}


def snapshot() -> dict[str, Any]:
    now = time.time()
    with locked_state() as state:
        return {
            **describe(state, now),
            "queue": [{"agent": w["agent"], "waiting_s": round(now - w["enqueued_at"])} for w in state["queue"]],
            "timeouts": {"idle_s": IDLE_TIMEOUT, "max_hold_s": MAX_HOLD, "queue_grace_s": WAITER_GRACE},
        }


def describe(state: dict[str, Any], now: float) -> dict[str, Any]:
    holder = state["holder"]
    out: dict[str, Any] = {"free": holder is None and state["paused"] is None}
    if state["paused"] is not None:
        out["paused_by_user"] = state["paused"].get("reason") or True
    if holder is not None:
        out["held_by"] = holder["agent"]
        out["held_file"] = holder["blend_file"] or None
        out["held_for_s"] = round(now - holder["acquired_at"])
        out["idle_s"] = round(now - holder["last_used"])
        out["expires_in_s"] = round(max(0.0, min(
            IDLE_TIMEOUT - (now - holder["last_used"]),
            MAX_HOLD - (now - holder["acquired_at"]),
        )))
    return out


def _busy_text(state: dict[str, Any], now: float, prefix: str) -> str:
    d = describe(state, now)
    if "paused_by_user" in d:
        who = "Blender is paused by the user"
    elif "held_by" in d:
        who = "Blender is in use by agent {!r} (file: {}, for {}s, lease ends within {}s)".format(
            d["held_by"], d["held_file"], d["held_for_s"], d["expires_in_s"])
    else:
        who = "Blender is free"
    return ("{:s} {:s}. Live Blender tools need a lease: call blender_acquire(agent_name, blend_file) "
            "to take it (it waits for you if busy), then pass the returned lease_id.").format(prefix, who)
