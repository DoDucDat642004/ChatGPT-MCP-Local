"""Find indexed names on macOS while leaving filesystem access unchanged."""

from .process import capture
import os
from pathlib import Path

from mcp.types import ToolAnnotations

MAX_OUTPUT_BYTES = 128 * 1024
MAX_RESULTS = 30


async def search_index(name: str) -> dict[str, list[str] | bool]:
    # Pass the search term as a separate argument to the system's Spotlight CLI.
    name = name.strip()
    if not name or len(name) > 128 or name.startswith("-") or not name.isprintable():
        raise ValueError("Enter a visible file or directory name of 1 to 128 characters.")
    if "/" in name or "\\" in name:
        raise ValueError("Search by name without a path.")
    data, truncated, code = await capture(
        ("/usr/bin/mdfind", "-0", "-name", name), env={"PATH": "/usr/bin:/bin"},
        timeout=10, limit=MAX_OUTPUT_BYTES,
    )
    if code is None:
        raise ValueError("Spotlight timed out. Try a more specific name.")
    if code:
        raise ValueError("Spotlight could not complete the search.")
    # Keep only complete NUL-delimited paths and filter by the literal basename.
    needle = name.casefold()
    matches = []
    for raw in data[:MAX_OUTPUT_BYTES].split(b"\0")[:-1]:
        path = Path(os.fsdecode(raw))
        if path.is_absolute() and needle in path.name.casefold():
            if len(matches) == MAX_RESULTS:
                truncated = True
                break
            matches.append(str(path))
    return {"paths": matches, "truncated": truncated}


def register(server):
    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    async def find_local_files(name: str) -> dict[str, list[str] | bool]:
        """Find file or directory paths by name through Spotlight on the Mac.

        Returns paths only. To read or modify a result, the user must share
        its directory locally and restart the server if it is outside the
        currently shared roots.
        """
        return await search_index(name)
