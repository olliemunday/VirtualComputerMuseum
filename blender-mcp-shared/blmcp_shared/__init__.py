"""
Shared-Blender MCP server.

Wraps the upstream Blender Lab MCP server (vendored as ``blmcp``) so several
agents can share one interactive Blender:

* ``*_for_cli`` tools and the docs tools are unchanged and fully parallel.
* Every live-Blender tool gains a required ``lease_id`` argument.  Without the
  active lease the call is refused with a message saying who holds Blender.
* New tools ``blender_acquire`` / ``blender_release`` / ``blender_reload`` /
  ``blender_lock_status`` manage the lease.  ``blender_acquire`` waits in a
  FIFO queue and returns as soon as Blender is free.
"""

from __future__ import annotations

__all__ = ("main",)

import argparse
import contextvars
import functools
import importlib
import inspect
import os
import pkgutil
from typing import Annotated, Any

import yaml
from mcp.server.fastmcp import FastMCP  # pylint: disable=import-error,no-name-in-module
from pydantic import Field

from blmcp_shared import lease

# The lease the current tool call is running under (set by the tool wrapper).
_current_lease: contextvars.ContextVar[str | None] = contextvars.ContextVar("blmcp_lease", default=None)

_LEASE_DOC = (
    "\n\n        lease_id: required. The lease from ``blender_acquire``; live Blender is shared "
    "between agents and this call is refused without the active lease."
)


class BlenderBusyError(ConnectionError):
    """
    Raised by the gated ``send_code`` when the caller holds no lease.

    Subclasses ``ConnectionError`` on purpose: upstream's ``synced_blend_for_cli``
    treats that as "no running Blender" and falls back to the file on disk, which
    is exactly what a ``*_for_cli`` call from a non-holder should do.
    """


def _install_send_code_gate() -> Any:
    """Replace ``blmcp.tools_helpers.connection.send_code`` before any tool imports it."""
    from blmcp.tools_helpers import connection

    original = connection.send_code

    def gated_send_code(code: str, strict_json: bool) -> dict[str, object]:
        if _current_lease.get() is None:
            raise BlenderBusyError("live Blender call without a lease")
        return original(code, strict_json)

    connection.send_code = gated_send_code
    return original


def _wrap_live_tool(fn: Any) -> Any:
    """Add a required keyword-only ``lease_id`` parameter and enforce it."""
    sig = inspect.signature(fn, eval_str=True)
    lease_param = inspect.Parameter(
        "lease_id",
        inspect.Parameter.KEYWORD_ONLY,
        annotation=Annotated[str, Field(description="Active lease from blender_acquire.")],
    )
    new_sig = sig.replace(parameters=[*sig.parameters.values(), lease_param])

    @functools.wraps(fn)
    def wrapper(*args: Any, lease_id: str, **kwargs: Any) -> Any:
        lease.touch(lease_id)  # raises LeaseError with a busy/expired explanation
        token = _current_lease.set(lease_id)
        try:
            return fn(*args, **kwargs)
        finally:
            _current_lease.reset(token)

    wrapper.__signature__ = new_sig  # type: ignore[attr-defined]
    del wrapper.__wrapped__  # stop inspect from following back to the original signature
    wrapper.__annotations__ = {
        **{n: p.annotation for n, p in new_sig.parameters.items()},
        "return": new_sig.return_annotation,
    }
    wrapper.__doc__ = (fn.__doc__ or "").rstrip() + _LEASE_DOC
    return wrapper


class _RegistrationProxy:
    """Stand-in for ``FastMCP`` passed to upstream ``register()`` functions."""

    def __init__(self, mcp: FastMCP, module_uses_live: bool) -> None:
        self._mcp = mcp
        self._module_uses_live = module_uses_live

    def tool(self, *args: Any, **kwargs: Any) -> Any:
        real_decorator = self._mcp.tool(*args, **kwargs)

        def decorator(fn: Any) -> Any:
            name = kwargs.get("name") or fn.__name__
            if self._module_uses_live and not name.endswith("_for_cli"):
                fn = _wrap_live_tool(fn)
            return real_decorator(fn)

        return decorator

    def __getattr__(self, item: str) -> Any:
        return getattr(self._mcp, item)


def main() -> int:
    parser = argparse.ArgumentParser(description="Shared-Blender MCP server (lease-gated).")
    parser.add_argument("--transport", "-t", choices=("stdio",), default="stdio")
    parser.parse_args()

    raw_send_code = _install_send_code_gate()

    # Blender executable for *_for_cli tools: honour BLENDER_PATH, else the macOS app bundle.
    if "BLENDER_PATH" not in os.environ:
        mac_app = "/Applications/Blender.app/Contents/MacOS/Blender"
        if os.path.exists(mac_app):
            os.environ["BLENDER_PATH"] = mac_app

    import blmcp

    data_dir = os.path.join(os.path.dirname(os.path.abspath(blmcp.__file__)), "data")
    with open(os.path.join(data_dir, "prompts.yml"), encoding="utf-8") as fh:
        prompts = yaml.safe_load(fh)
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "instructions.md"), encoding="utf-8") as fh:
        shared_instructions = fh.read()

    mcp = FastMCP(
        "blender-mcp-shared",
        instructions=shared_instructions + "\n\n" + str(prompts["initial_instructions"]),
    )

    import blmcp.tools as tools_pkg

    for _importer, modname, _ispkg in pkgutil.iter_modules(tools_pkg.__path__):
        if modname.endswith("_toolcode") or modname.startswith("_template_"):
            continue
        mod = importlib.import_module("blmcp.tools.{:s}".format(modname))
        if hasattr(mod, "register"):
            mod.register(_RegistrationProxy(mcp, module_uses_live=hasattr(mod, "send_code")))

    from blmcp_shared import tools as lease_tools

    lease_tools.register(mcp, raw_send_code)

    mcp.run(transport="stdio")
    return 0
