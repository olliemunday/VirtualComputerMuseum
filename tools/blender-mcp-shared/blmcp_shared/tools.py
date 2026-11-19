"""
Lease-management MCP tools: acquire / release / reload / status.
"""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Callable
from typing import Any

from mcp.server.fastmcp import FastMCP  # pylint: disable=import-error,no-name-in-module
from mcp.types import ToolAnnotations  # pylint: disable=import-error,no-name-in-module

from blmcp_shared import lease

_MAX_WAIT = 240.0
_POLL = 1.0

SendCode = Callable[[str, bool], dict[str, object]]


def _open_code(path: str) -> str:
    """Python run inside GUI Blender: back up unsaved work, then open *path* from disk."""
    return (
        "import bpy, os, time\n"
        "recovery = None\n"
        "if bpy.data.is_dirty:\n"
        "    os.makedirs({rec!r}, exist_ok=True)\n"
        "    stem = os.path.splitext(os.path.basename(bpy.data.filepath) or 'untitled.blend')[0]\n"
        "    recovery = os.path.join({rec!r}, stem + time.strftime('-%Y%m%d-%H%M%S') + '.blend')\n"
        "    bpy.ops.wm.save_as_mainfile(filepath=recovery, copy=True)\n"
        "bpy.ops.wm.open_mainfile(filepath={path!r})\n"
        "result = {{'opened': bpy.data.filepath, 'recovery_copy_of_previous_unsaved_work': recovery}}\n"
    ).format(rec=lease.RECOVERY_DIR, path=path)


def _gui_call(send_code: SendCode, code: str) -> dict[str, Any]:
    response = send_code(code, True)
    if response.get("status") != "ok":
        raise RuntimeError("Blender error: {}".format(response.get("message", "unknown error")))
    result = response.get("result")
    return result if isinstance(result, dict) else {"result": result}


def register(mcp: FastMCP, send_code: SendCode) -> None:

    @mcp.tool(annotations=ToolAnnotations(title="Acquire Shared Blender", destructiveHint=False))
    async def blender_acquire(agent_name: str, blend_file: str = "", wait_seconds: float = 90.0) -> dict[str, Any]:
        """
        Take the lock on the shared interactive Blender, waiting in line if another agent has it.

        Live Blender is ONE window shared by several agents. Call this before any live tool
        (screenshots, execute_blender_code, get_objects_summary, jump_to_*, render_viewport_*).

        * agent_name: a short name unique to you (e.g. "chair-model"); use the same name on every call
          so you keep your place in the queue.
        * blend_file: absolute path of the .blend to open from disk once you hold the lock
          (empty = keep whatever is open). Save your CLI edits to disk first.
        * wait_seconds: how long to wait for the lock in this call (max 240).

        Returns status "acquired" with a lease_id (pass it to every live tool), or status "busy"
        with who holds Blender and your queue position. On "busy", do other work (e.g. *_for_cli
        tools) or call blender_acquire again with the same agent_name to keep waiting.
        The lease ends when you call blender_release, after a few minutes of not using live tools,
        or at the max hold time. Release as soon as you have checked what you needed.
        """
        agent = agent_name.strip() or "agent"
        path = os.path.abspath(os.path.expanduser(blend_file)) if blend_file.strip() else ""
        if path and not os.path.isfile(path):
            return {"status": "error", "message": "blend_file does not exist: {:s}".format(path)}

        start = time.monotonic()
        deadline = start + max(0.0, min(float(wait_seconds), _MAX_WAIT))
        while True:
            attempt = await asyncio.to_thread(lease.try_acquire, agent, path)
            if attempt["granted"] or time.monotonic() >= deadline:
                break
            await asyncio.sleep(_POLL)
        waited = round(time.monotonic() - start)

        if not attempt["granted"]:
            busy = {k: v for k, v in attempt.items() if k != "granted"}
            return {
                "status": "busy",
                "waited_s": waited,
                **busy,
                "message": (
                    "Blender is still busy. You are #{pos} of {n} in the queue. Keep working with the "
                    "*_for_cli tools if you can, then call blender_acquire again with agent_name={agent!r} "
                    "to keep your place (kept for {grace:.0f}s after this call returns)."
                ).format(pos=attempt["position"], n=attempt["queue_length"], agent=agent,
                         grace=lease.WAITER_GRACE),
            }

        holder = attempt["holder"]
        lease_id = holder["lease_id"]
        opened: dict[str, Any] = {}
        if path:
            try:
                opened = await asyncio.to_thread(_gui_call, send_code, _open_code(path))
            except Exception as ex:
                await asyncio.to_thread(lease.release, lease_id)
                return {"status": "error", "message": "Got the lock but could not open the file: {}".format(ex)}

        return {
            "status": "acquired",
            "lease_id": lease_id,
            "waited_s": waited,
            "already_held": attempt["reused"],
            "blend_file": path or None,
            **opened,
            "message": (
                "Blender is yours. Pass lease_id={lid!r} to every live tool. The lease ends after "
                "{idle:.0f}s without a live call or {maxh:.0f}s in total. GUI edits are NOT saved unless "
                "you release with save=True. Call blender_release as soon as you're done looking."
            ).format(lid=lease_id, idle=lease.IDLE_TIMEOUT, maxh=lease.MAX_HOLD),
        }

    @mcp.tool(annotations=ToolAnnotations(title="Release Shared Blender", destructiveHint=False))
    async def blender_release(lease_id: str, save: bool = False) -> dict[str, Any]:
        """
        Give the shared Blender back so the next waiting agent can use it.

        save=True first saves the open file in the GUI (only if you edited in the GUI and want
        to keep it). Default False: GUI changes are discarded when the next agent opens a file.
        """
        try:
            holder = await asyncio.to_thread(lease.touch, lease_id)
        except lease.LeaseError as ex:
            return {"status": "not_held", "message": str(ex)}
        saved = None
        if save:
            try:
                saved = (await asyncio.to_thread(
                    _gui_call, send_code,
                    "import bpy\nbpy.ops.wm.save_mainfile()\nresult = {'saved': bpy.data.filepath}\n",
                ))["saved"]
            except Exception as ex:
                return {"status": "error", "message": "Save failed; lease still held: {}".format(ex)}
        await asyncio.to_thread(lease.release, lease_id)
        snap = await asyncio.to_thread(lease.snapshot)
        nxt = snap["queue"][0]["agent"] if snap["queue"] else None
        return {"status": "released", "saved": saved, "agent": holder["agent"], "next_in_queue": nxt}

    @mcp.tool(annotations=ToolAnnotations(title="Reload Blend From Disk", destructiveHint=True))
    async def blender_reload(lease_id: str, blend_file: str = "") -> dict[str, Any]:
        """
        While holding the lease, re-open a .blend from disk in the GUI (discarding GUI edits).

        Use after changing the file with *_for_cli tools to view the new version without
        giving up your place. blend_file defaults to the file given to blender_acquire.
        """
        try:
            holder = await asyncio.to_thread(lease.touch, lease_id)
        except lease.LeaseError as ex:
            return {"status": "not_held", "message": str(ex)}
        path = os.path.abspath(os.path.expanduser(blend_file)) if blend_file.strip() else holder["blend_file"]
        if not path or not os.path.isfile(path):
            return {"status": "error", "message": "No valid blend_file to reload: {!r}".format(path)}
        try:
            opened = await asyncio.to_thread(_gui_call, send_code, _open_code(path))
        except Exception as ex:
            return {"status": "error", "message": str(ex)}
        return {"status": "reloaded", **opened}

    @mcp.tool(annotations=ToolAnnotations(title="Shared Blender Status", readOnlyHint=True))
    async def blender_lock_status() -> dict[str, Any]:
        """Who holds the shared Blender, for how long, and who is waiting. Does not change anything."""
        return await asyncio.to_thread(lease.snapshot)
