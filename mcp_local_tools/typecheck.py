"""Run the type checker configured at startup."""

from .process import capture
import os

from mcp.types import ToolAnnotations
from .limits import TYPECHECK_OUTPUT_BYTES, TYPECHECK_TIMEOUT


async def run_project_command(working_dir, command) -> dict[str, int | bool | str | None]:
    # Pass basic platform settings without passing tunnel or API credentials.
    allowed_env = {
        "HOME", "USERPROFILE", "PATH", "SYSTEMROOT", "WINDIR",
        "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL", "LOCALAPPDATA", "APPDATA",
    }
    env = {name: value for name, value in os.environ.items() if name.upper() in allowed_env}
    excerpt, truncated, exit_code = await capture(
        command, cwd=working_dir, env=env, timeout=TYPECHECK_TIMEOUT,
        limit=TYPECHECK_OUTPUT_BYTES, merge_errors=True,
    )
    return {
        "exit_code": exit_code,
        "timed_out": exit_code is None,
        "truncated": truncated,
        "output": excerpt.decode("utf-8", errors="replace"),
    }


def register(server, typecheck):
    working_dir, command = typecheck

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False))
    async def run_typecheck() -> dict[str, int | bool | str | None]:
        """Run the locally configured project type checker and return its results."""
        return await run_project_command(working_dir, command)
