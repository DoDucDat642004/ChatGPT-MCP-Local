"""Return configured aliases and their absolute paths. Use an alias as root."""

from mcp.types import ToolAnnotations


def register(server, roots):
    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    # Expose the configured root for client verification.
    def list_allowed_directories() -> dict[str, str]:
        """Return configured aliases and their absolute paths. Use an alias as root."""
        return {alias: str(path) for alias, path in roots.items()}
