"""List shared directories and search UTF-8 text."""

import os
from contextlib import contextmanager

from mcp.types import ToolAnnotations
from .limits import MAX_BYTES


def register(server, target, read_file):
    windows = os.name == "nt"

    @contextmanager
    def directory_entries(path: str, root: str):
        # The final component is only a placeholder for opening the directory.
        marker = ".mcp-directory" if path == "." else f"{path}/.mcp-directory"
        with target(marker, root) as (parent_fd, name):
            source = name.parent if windows else parent_fd
            with os.scandir(source) as entries:
                yield entries

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def list_directory(path: str = ".", root: str = "default") -> dict[str, list[str] | bool]:
        """List one shared directory. Use '.' for the root. Return up to 200 entries."""
        items = []
        with directory_entries(path, root) as entries:
            for entry in entries:
                if len(items) == 200:
                    return {"entries": sorted(items), "truncated": True}
                kind = "dir" if entry.is_dir(follow_symlinks=False) else "entry"
                items.append(f"[{kind}] {entry.name}")
        return {"entries": sorted(items), "truncated": False}

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def search_text(
        query: str, path: str = ".", root: str = "default", case_sensitive: bool = True
    ) -> dict[str, list[str] | bool]:
        """Find literal text in UTF-8 files. Skip hidden entries and common build directories."""
        if not query or len(query) > 1024 or "\n" in query or "\r" in query:
            raise ValueError("Enter a single-line query of 1 to 1024 characters.")
        needle = query if case_sensitive else query.casefold()
        ignored = {"node_modules", "vendor", "dist", "build", "__pycache__", "venv"}
        pending = [path]
        matches = []
        visited = 0
        bytes_scanned = 0
        while pending:
            folder = pending.pop()
            files = []
            with directory_entries(folder, root) as entries:
                for entry in entries:
                    visited += 1
                    if visited > 2000:
                        return {"matches": matches, "truncated": True}
                    if entry.name.startswith(".") or entry.name in ignored:
                        continue
                    relative = entry.name if folder == "." else f"{folder}/{entry.name}"
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(relative)
                    elif entry.is_file(follow_symlinks=False):
                        files.append(relative)
            for relative in files:
                try:
                    content = read_file(relative, root)
                except (OSError, ValueError):
                    # Skip unreadable files, unsupported entries, and non-UTF-8 data.
                    continue
                bytes_scanned += len(content.encode("utf-8"))
                if bytes_scanned > 16 * MAX_BYTES:
                    return {"matches": matches, "truncated": True}
                for number, line in enumerate(content.splitlines(), start=1):
                    if needle in (line if case_sensitive else line.casefold()):
                        matches.append(f"{relative}:{number}: {line[:300]}")
                        if len(matches) == 100:
                            return {"matches": matches, "truncated": True}
        return {"matches": matches, "truncated": False}
