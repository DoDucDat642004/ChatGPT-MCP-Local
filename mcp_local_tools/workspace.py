"""Scoped edits, working-tree status and operator-configured project tasks."""

import shutil

from mcp.types import ToolAnnotations
from .typecheck import run_project_command


def register(server, roots, target, read, update, commands):
    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
    def apply_patch(path: str, old_text: str, new_text: str, root: str = "default") -> str:
        """Replace one exact, unique text fragment. Reject stale or ambiguous matches."""
        with target(path, root):
            original = read(path, root)
            if not old_text or original.count(old_text) != 1:
                raise ValueError("Expected one exact, non-empty match.")
            return update(path, original.replace(old_text, new_text, 1), root)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    async def git_status(root: str = "default") -> dict:
        """List staged, unstaged and untracked entries within the selected root."""
        git = shutil.which("git")
        if not git or root not in roots:
            raise ValueError("Git and a registered root are required.")
        return await run_project_command(
            roots[root],
            [git, "--no-optional-locks", "-c", "core.fsmonitor=false", "status",
             "--short", "--no-renames", "--untracked-files=all", "--", "."],
        )

    if commands:
        @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
        def list_tasks() -> list[str]:
            """List project commands configured at startup."""
            return sorted(commands)

        @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
        async def run_task(name: str, root: str = "default") -> dict:
            """Run a configured test, build or lint task from a registered root."""
            if name not in commands or root not in roots:
                raise ValueError("Unknown command or root.")
            return await run_project_command(roots[root], commands[name])
