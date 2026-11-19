# Shared Blender: lock protocol (read first)

The live Blender window is shared by several agents working on different .blend files, and
only one agent can use it at a time. Every live tool (screenshots, `execute_blender_code`,
`get_objects_summary`, `get_object_detail_summary`, `jump_to_*`, `render_*_to_path`, and the
summary tools without `_for_cli`) requires a `lease_id`.

Workflow:
1. Do your real work with the `*_for_cli` tools on your own .blend file. They run in a private
   background Blender, need no lock and run in parallel with other agents. End each edit
   script by saving: `bpy.ops.wm.save_mainfile()`. Otherwise the change is lost.
2. When you need to *see* the model (screenshots, view-dependent operators, live inspection):
   `blender_acquire(agent_name="<your unique name>", blend_file="<abs path>")`.
   - `status: "acquired"`: you get a `lease_id` and your file is open in the GUI.
   - `status: "busy"`: someone else holds the lock. You're told who, for how long, and your
     place in the queue. Do other CLI work, or call `blender_acquire` again with the same
     `agent_name` to keep waiting. When it returns "acquired", Blender is free and yours.
3. Pass `lease_id` to every live tool. After further CLI edits, use
   `blender_reload(lease_id)` to view the new version from disk.
4. `blender_release(lease_id)` as soon as you've looked. Never hold the lock while you think
   or write code. GUI edits are discarded unless you release with `save=True`.

The lease also ends on its own after a few minutes without a live call. If a live tool says
your lease is not active, call `blender_acquire` again. Never edit another agent's .blend
file. `blender_lock_status` shows the current holder and queue.
