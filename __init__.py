"""Load the batch route and the Batch button through ComfyUI's extension entry point, with no node."""

from __future__ import annotations

from typing import override

from comfy_api.latest import ComfyExtension, io

from .src.comfy.routes import register_routes

WEB_DIRECTORY = './web'


class Extension(ComfyExtension):
    """Register the batch route, and list no node, because a batch is a tool, not a node."""

    @override
    async def on_load(self) -> None:
        """Register the local route that the Batch button calls."""
        register_routes()

    @override
    async def get_node_list(self) -> list[type[io.ComfyNode]]:
        """Return no node class.

        Returns:
            An empty list, as the extension registers no node.

        """
        return []


async def comfy_entrypoint() -> Extension:
    """Hand ComfyUI the extension.

    Returns:
        The extension that registers the batch route and lists no node.

    """
    return Extension()


__all__ = ['WEB_DIRECTORY', 'comfy_entrypoint']
