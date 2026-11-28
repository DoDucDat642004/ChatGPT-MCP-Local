"""Permanently delete one regular file at a relative path."""

import os

from mcp.types import ToolAnnotations


def register(server, target, regular_file):
    @server.tool(
        # Pass effect metadata to the MCP client.
        annotations=ToolAnnotations(
            # Mark the tool as mutating and destructive. A repeat can fail if the file is gone.
            readOnlyHint=False, destructiveHint=True, idempotentHint=False
        )
    )
    # Accept the relative path of one file to delete.
    def delete_file(path: str, root: str = "default") -> str:
        """Permanently delete one regular file at a relative path."""
        # Resolve the target and keep its parent directory open for this operation.
        with target(path, root) as (parent_fd, name):
            # Inspect the entry without following a symlink and require a regular file.
            regular_file(os.stat(name, dir_fd=parent_fd, follow_symlinks=False))
            # Permanently remove the validated file entry from its parent directory.
            os.unlink(name, dir_fd=parent_fd)
        # Confirm which file entry was removed.
        return f"Deleted {path}"
