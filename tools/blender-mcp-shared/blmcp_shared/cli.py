"""
``blender-lock``: command-line control of the shared Blender lease for the human.

    blender-lock status            who holds Blender, who is waiting
    blender-lock pause [reason]    stop agents using live Blender (you want to use it)
    blender-lock resume            let agents use it again
    blender-lock release           force-release the current agent's lease
"""

from __future__ import annotations

import json
import sys

from blmcp_shared import lease


def main() -> int:
    args = sys.argv[1:]
    cmd = args[0] if args else "status"
    if cmd == "status":
        print(json.dumps(lease.snapshot(), indent=2))
    elif cmd == "pause":
        lease.set_paused(" ".join(args[1:]) or "user is using Blender")
        print("Paused: agents will be told Blender is in use by you. Holder (if any) loses access now.")
    elif cmd == "resume":
        lease.set_paused(None)
        print("Resumed: agents can acquire Blender again.")
    elif cmd == "release":
        holder = lease.force_release()
        print("Released lease of {!r}.".format(holder["agent"]) if holder else "No lease was held.")
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
