import json
import argparse
import os
import re
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from mcp_local_tools import (
    workspace,
    browse_files,
    create_file,
    delete_file,
    find_local_files,
    git_diff,
    list_allowed_directories,
    read_file,
    typecheck as typecheck_tool,
    update_file,
)
from mcp_local_tools.filesystem import make_file_access


def build_server(
    roots: dict[str, Path],
    typecheck: tuple[Path, tuple[str, ...]] | None = None,
    spotlight: bool = False,
    commands=None,
) -> FastMCP:
    """Wire the MCP tools to one shared set of filesystem access checks."""
    server = FastMCP("Local File CRUD")
    target, regular_file, file_bytes, write_new = make_file_access(roots)
    create_file.register(server, target, file_bytes, write_new)
    read = read_file.register(server, target, regular_file)
    update = update_file.register(server, target, regular_file, file_bytes, write_new)
    delete_file.register(server, target, regular_file)
    list_allowed_directories.register(server, roots)
    browse_files.register(server, target, read)
    git_diff.register(server, roots, read)
    workspace.register(server, roots, target, read, update, commands or {})
    if spotlight:
        find_local_files.register(server)
    if typecheck is not None:
        typecheck_tool.register(server, typecheck)
    return server


def main() -> None:
    # Use the module docstring as the command-line help description.
    parser = argparse.ArgumentParser(description=__doc__)
    # Require a shared directory path as a positional argument.
    parser.add_argument("root", type=Path, help="Existing directory to share")
    # Parse the arguments provided by the launcher.
    parser.add_argument("--allow", action="append", default=[], metavar="ALIAS=FOLDER",
                        help="Share another existing folder under a distinct alias. Repeat as needed.")
    parser.add_argument("--typecheck-root", default="default", metavar="ALIAS",
                        help="Run the type checker from this shared folder.")
    parser.add_argument("--typecheck-executable", type=Path, metavar="ABSOLUTE_PATH",
                        help="Enable the typecheck tool with this fixed executable.")
    parser.add_argument("--typecheck-arg", action="append", default=[], metavar="ARG",
                        help="Append one fixed argument. Use --typecheck-arg=-m for flags.")
    parser.add_argument(
        "--spotlight", action="store_true",
        help="Enable Mac-wide Spotlight name discovery. File access still uses shared roots.",
    )
    parser.add_argument("--commands", type=Path, help="Local JSON file mapping task names to fixed argument arrays.")
    args = parser.parse_args()
    if args.spotlight and (sys.platform != "darwin" or not os.access("/usr/bin/mdfind", os.X_OK)):
        parser.error("--spotlight requires macOS with /usr/bin/mdfind.")
    # Check that the operating system supports the POSIX file APIs used here.
    if os.name not in {"posix", "nt"}:
        # Exit early on an unsupported platform.
        parser.error("This server requires Windows, macOS, or Linux.")
    def shared_directory(path: Path) -> Path:
        # Keep Windows path entries visible to the reparse-point checks.
        path = path.expanduser()
        resolved = path.absolute() if os.name == "nt" else path.resolve(strict=True)
        if not resolved.is_dir():
            raise ValueError(f"Not a directory: {resolved}")
        return resolved

    try:
        roots = {"default": shared_directory(args.root)}
        for entry in args.allow:
            alias, separator, directory = entry.partition("=")
            if (
                not separator or not directory
                or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", alias)
                or alias in roots
            ):
                raise ValueError(f"Expected a unique ALIAS=FOLDER, got: {entry}")
            roots[alias] = shared_directory(Path(directory))

        typecheck = None
        if args.typecheck_executable:
            executable = args.typecheck_executable.expanduser()
            if not executable.is_absolute() or not executable.is_file():
                raise ValueError("The type-check executable must be an existing absolute file path.")
            if os.name == "nt" and executable.suffix.lower() != ".exe":
                raise ValueError("Select a Windows .exe, such as a Python or Node interpreter.")
            if args.typecheck_root not in roots:
                raise ValueError("Unknown type-check root alias.")
            typecheck = (
                roots[args.typecheck_root],
                (str(executable), *args.typecheck_arg),
            )
        elif args.typecheck_arg or args.typecheck_root != "default":
            raise ValueError("Type-check options require --typecheck-executable.")
    except (OSError, ValueError) as error:
        parser.error(str(error))

    # Start the MCP server using standard input and output.
    commands = {}
    if args.commands:
        try:
            config = args.commands.expanduser().resolve(strict=True)
            if any(config.is_relative_to(root.resolve()) for root in roots.values()):
                parser.error("Store the command configuration outside writable roots.")
            commands = json.loads(config.read_text(encoding="utf-8"))
            if not isinstance(commands, dict) or not all(
                isinstance(argv, list) and argv and all(isinstance(arg, str) for arg in argv)
                and Path(argv[0]).is_absolute() and Path(argv[0]).is_file()
                for argv in commands.values()
            ):
                parser.error("Each command needs an absolute executable path and fixed arguments.")
        except (OSError, ValueError) as error:
            parser.error(str(error))
    build_server(roots, typecheck, spotlight=args.spotlight, commands=commands).run(transport="stdio")


# Start the server only when this file is executed directly.
if __name__ == "__main__":
    # Call the command-line entry point.
    main()
