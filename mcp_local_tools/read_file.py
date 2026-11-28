"""Read up to 2 MiB from a UTF-8 text file at a relative path."""

import os
from contextlib import nullcontext

from mcp.types import ToolAnnotations
from .filesystem import pin_windows_path
from .limits import MAX_BYTES


def register(server, target, regular_file):
    windows = os.name == "nt"
    no_follow = getattr(os, "O_NOFOLLOW", 0)
    binary_mode = getattr(os, "O_BINARY", 0)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    # Accept the relative path of a text file to read.
    def read_file(path: str, root: str = "default") -> str:
        """Read up to 2 MiB from a UTF-8 text file at a relative path."""
        # Resolve the target and keep its parent directory open for this operation.
        with target(path, root) as (parent_fd, name):
            # Pin the Windows file before opening it by name.
            guard = pin_windows_path(name, directory=False) if windows else nullcontext()
            with guard:
                flags = os.O_RDONLY | no_follow | getattr(os, "O_NONBLOCK", 0) | binary_mode
                fd = os.open(name, flags, dir_fd=parent_fd)
                with os.fdopen(fd, "rb") as file:
                    # Validate the exact file handle before reading bytes.
                    regular_file(os.fstat(file.fileno()))
                    data = file.read(MAX_BYTES + 1)
        # Compare the payload size with the configured limit.
        if len(data) > MAX_BYTES:
            # Stop the operation when the content exceeds the size limit.
            raise ValueError("File exceeds the 2 MiB text limit.")
        # Decode the bytes as UTF-8 and return the resulting text.
        return data.decode("utf-8")

    return read_file
