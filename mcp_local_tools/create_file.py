"""Create a UTF-8 text file at a relative path. Fail if it already exists."""

from mcp.types import ToolAnnotations


def register(server, target, file_bytes, write_new):
    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False))
    # Accept a relative path and the initial text for a new file.
    def create_file(path: str, content: str, root: str = "default") -> str:
        """Create a UTF-8 text file at a relative path. Fail if it already exists."""
        # Encode the supplied text and check its size before writing.
        data = file_bytes(content)
        # Resolve the target and keep its parent directory open for this operation.
        with target(path, root) as (parent_fd, name):
            # Write the new file using the default owner-only permissions.
            write_new(parent_fd, name, data)
        # Confirm which file was created.
        return f"Created {path}"
