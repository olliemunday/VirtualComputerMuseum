# Blender MCP (shared)

A drop-in replacement for the Blender Lab MCP connector (1.0.3). It lets several agents work
on different .blend files at once while sharing one live Blender window, taking turns.

- **`*_for_cli` tools and docs tools**: unchanged. Each call runs in its own background
  Blender, so agents work fully in parallel.
- **Live tools** (screenshots, `execute_blender_code`, `get_objects_summary`, `jump_to_*`,
  `render_*`, …): now take a required `lease_id`. Without the active lease the call is refused
  with a message saying who has Blender, on which file, and for how long.
- **New tools:**

| Tool | What it does |
|---|---|
| `blender_acquire(agent_name, blend_file, wait_seconds=90)` | Waits in a FIFO queue. Returns `acquired` + `lease_id` and opens `blend_file` from disk as soon as Blender is free, or `busy` + holder + your queue position if the wait runs out (call again to keep your place). |
| `blender_release(lease_id, save=False)` | Gives Blender back. The next agent in line gets it immediately. |
| `blender_reload(lease_id, blend_file?)` | Re-opens the file from disk (after more CLI edits) without giving up the lock. |
| `blender_lock_status()` | Who holds it, how long, who's waiting. |

Tool names stay `mcp__Blender__*`, and the Blender add-on is the same one you already have.

## Safety rules built in
- **The lease ends on its own** after 180 s without a live call, after 900 s in total, or if
  the holder's session exits. A crashed agent can't block the others.
- **Your unsaved work is backed up.** If Blender has unsaved changes when an agent opens a
  file, a copy is saved to `~/.blender-mcp-shared/recovery/` first.
- **Agent GUI edits are discarded** unless the agent releases with `save=True`. Agents edit
  through CLI and use the GUI to look.
- **Locking works across all sessions and subagents.** The lock is a file lock, so it holds
  across every session and every subagent.

## Install (replacing the current connector)
1. Build: `./build_mcpb.sh` → `blender-shared.mcpb`
2. Claude desktop → **Settings → Extensions** → **disable** the existing "Blender" extension
   (keep it installed so you can switch back).
3. Install `blender-shared.mcpb` (drag it onto the Extensions page, or use "Install extension…").
4. Start a new session. Its Blender tools will show the `lease_id` parameter and the
   `blender_acquire` / `blender_release` tools.

To roll back, disable "Blender (shared)" and re-enable the original.

## You using Blender yourself
```
uv run --directory "<this folder>" blender-lock pause "I'm modelling"   # agents get "paused by user"
uv run --directory "<this folder>" blender-lock resume
uv run --directory "<this folder>" blender-lock status
uv run --directory "<this folder>" blender-lock release                  # kick the current holder
```

## Tuning (environment variables)
`BLENDER_MCP_IDLE_TIMEOUT` (180), `BLENDER_MCP_MAX_HOLD` (900), `BLENDER_MCP_WAITER_GRACE` (120),
`BLENDER_MCP_SHARED_DIR` (`~/.blender-mcp-shared`), `BLENDER_PATH` (defaults to
`/Applications/Blender.app/Contents/MacOS/Blender`), plus upstream's `BLENDER_MCP_HOST/PORT`.

## Layout
- `blmcp/`: upstream Blender Lab server, vendored unmodified (GPL-3.0-or-later).
- `blmcp_shared/`: the lease layer (`lease.py` state and file lock, `tools.py` the new tools,
  `__init__.py` which wraps live tools, `cli.py` the `blender-lock` command, `instructions.md`
  the protocol given to agents).
