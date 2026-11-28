"""Compare an existing shared UTF-8 file with its committed Git HEAD version."""

import difflib
import itertools
import os
import shutil
from .process import capture

from mcp.types import ToolAnnotations
from .limits import MAX_BYTES


def register(server, roots, read_file):
    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    async def git_diff(path: str, root: str = "default") -> str:
        """Compare an existing shared UTF-8 file with its committed Git HEAD version."""
        current = read_file(path, root)
        git = shutil.which("git")
        if git is None:
            raise ValueError("Git is required for git_diff.")
        # Use a fixed Git command and suppress network fetches for missing objects.
        allowed = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR"}
        env = {key: value for key, value in os.environ.items() if key.upper() in allowed}
        env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.devnull)
        committed, truncated, code = await capture(
            (git, "cat-file", "blob", f"HEAD:./{path}"), cwd=roots[root], env=env,
            timeout=15, limit=MAX_BYTES,
        )
        if code is None:
            raise ValueError("Git timed out.")
        if code:
            raise ValueError("Could not find this file in Git HEAD.")
        if truncated:
            raise ValueError("The committed file exceeds the 2 MiB text limit.")
        before = committed.decode("utf-8").splitlines(keepends=True)
        after = current.splitlines(keepends=True)
        if max(len(before), len(after)) > 4000:
            raise ValueError("Git diff supports files of up to 4,000 lines.")
        lines = difflib.unified_diff(
            before, after,
            fromfile=f"HEAD/{path}", tofile=f"working/{path}",
        )
        excerpt = list(itertools.islice(lines, 201))
        diff = "".join(
            line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
            for line in excerpt[:200]
        )
        if len(diff) > 20_000 or len(excerpt) > 200:
            return diff[:20_000] + "\n[diff truncated]"
        return diff or "No changes from HEAD."
