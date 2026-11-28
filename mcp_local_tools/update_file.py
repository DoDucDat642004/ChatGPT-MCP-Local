"""Replace the content of an existing UTF-8 text file at a relative path."""

import os
from uuid import uuid4

from mcp.types import ToolAnnotations


def register(server, target, regular_file, file_bytes, write_new):
    windows = os.name == "nt"

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
    # Accept the file path and its complete replacement content.
    def update_file(path: str, content: str, root: str = "default") -> str:
        """Replace the content of an existing UTF-8 text file at a relative path."""
        # Encode the supplied text and check its size before writing.
        data = file_bytes(content)
        # Resolve the target and keep its parent directory open for this operation.
        with target(path, root) as (parent_fd, name):
            # Inspect the existing entry and retrieve its permission bits.
            info = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
            # Reject unsupported entries before preparing a replacement.
            regular_file(info)
            # Choose a temporary name in the same directory as the target.
            temp_name = f".mcp-update-{uuid4().hex}"
            if windows:
                temp_name = name.with_name(temp_name)
            # Write the replacement while preserving the original permission bits.
            write_new(parent_fd, temp_name, data, info.st_mode & 0o777)
            # Set up cleanup for the operation that follows.
            try:
                # Atomically replace the destination directory entry with the temporary file.
                os.replace(
                    # Resolve both names inside the same open parent directory.
                    temp_name, name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd
                )
            # Handle a failure or interruption so the unfinished file can be removed.
            except BaseException:
                # Remove the temporary file if the replacement fails.
                os.unlink(temp_name, dir_fd=parent_fd)
                # Propagate the original error after cleanup succeeds.
                raise
        # Confirm which file was updated.
        return f"Updated {path}"

    return update_file
