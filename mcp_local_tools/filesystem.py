"""Resolve authorized paths and provide shared filesystem helpers."""

import os
import stat
from contextlib import ExitStack, contextmanager
from pathlib import Path
from threading import RLock

from .limits import MAX_BYTES

@contextmanager
def pin_windows_path(path: Path, *, directory: bool):
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    open_handle = kernel.CreateFileW
    open_handle.argtypes = (
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    )
    open_handle.restype = wintypes.HANDLE
    close_handle = kernel.CloseHandle
    close_handle.argtypes = (wintypes.HANDLE,)
    close_handle.restype = wintypes.BOOL

    # Open the entry itself, including any reparse point, for inspection.
    flags = 0x02000000 | 0x00200000  # BACKUP_SEMANTICS | OPEN_REPARSE_POINT
    share = 0x1 | (0x2 if directory else 0)  # FILE_SHARE_READ / FILE_SHARE_WRITE
    handle = open_handle(str(path), 0x80, share, None, 3, flags, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        info = path.lstat()
        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Windows reparse points are not supported.")
        if directory and not stat.S_ISDIR(info.st_mode):
            raise NotADirectoryError(path)
        if not directory and not stat.S_ISREG(info.st_mode):
            raise ValueError("Expected a regular file.")
        yield
    finally:
        close_handle(handle)


def make_file_access(roots: dict[str, Path]):
    windows = os.name == "nt"
    no_follow = getattr(os, "O_NOFOLLOW", 0)
    binary_mode = getattr(os, "O_BINARY", 0)
    directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | no_follow
    # Keep an open handle to the shared root for relative lookups.
    root_fds = {} if windows else {
        alias: os.open(path, directory_flags) for alias, path in roots.items()
    }
    # Allow one tool at a time to perform filesystem operations.
    lock = RLock()

    # 3.1. Path resolution and file helpers

    # Run cleanup when the calling tool leaves its with block.
    @contextmanager
    # Resolve a relative path into its parent directory handle and final name.
    def target(path: str, root: str):
        # Resolve only aliases supplied when the server started.
        if root not in roots:
            raise ValueError("Unknown shared root. Call list_allowed_directories.")
        shared_path = roots[root]
        # Separate the path into directory components and a final filename.
        parts = path.split("/")
        # Reject backslashes and colons before checking each path component.
        if "\\" in path or ":" in path or any(
            # Reject empty components, the current directory, and parent traversal.
            part in {"", ".", ".."} for part in parts
        ):
            # Tell the caller to provide a path under the shared root.
            raise ValueError("Use a relative path within the shared directory.")

        if windows:
            # Block device names, Win32 aliases, and alternate path syntax.
            reserved = {"CON", "PRN", "AUX", "NUL"}
            reserved.update(f"{kind}{digit}" for kind in ("COM", "LPT") for digit in "123456789¹²³")
            if any(
                part.endswith((" ", "."))
                or part.split(".", 1)[0].rstrip(" ").upper() in reserved
                or any(char in '<>"|?*' or ord(char) < 32 for char in part)
                for part in parts
            ):
                raise ValueError("Use ordinary Windows file and directory names.")

            with lock, ExitStack() as stack:
                # Pin the root and all parents before passing an absolute path to Python.
                for parent in reversed(shared_path.parents):
                    stack.enter_context(pin_windows_path(parent, directory=True))
                stack.enter_context(pin_windows_path(shared_path, directory=True))
                parent = shared_path
                for part in parts[:-1]:
                    parent = parent / part
                    stack.enter_context(pin_windows_path(parent, directory=True))
                yield None, parent / parts[-1]
            return

        # Hold the process-local lock until the caller finishes the operation.
        with lock:
            # Duplicate the root handle so cleanup leaves the original open.
            parent_fd = os.dup(root_fds[root])
            # Set up cleanup for the operation that follows.
            try:
                # Visit the parent directories from the root down.
                for part in parts[:-1]:
                    # Open the next directory relative to the current handle.
                    next_fd = os.open(part, directory_flags, dir_fd=parent_fd)
                    # Release the directory handle that this block owns.
                    os.close(parent_fd)
                    # Use the newly opened directory for the next lookup.
                    parent_fd = next_fd
                # Let the tool use the open parent handle and the final name.
                yield parent_fd, parts[-1]
            # Release the handle on both success and failure.
            finally:
                # Release the directory handle that this block owns.
                os.close(parent_fd)

    # Validate metadata before reading, updating, or deleting an existing file.
    def regular_file(info: os.stat_result) -> None:
        # Require a regular file with exactly one directory entry.
        if windows and info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Windows reparse points are not supported.")
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            # Report an unsupported file type or hard-link count.
            raise ValueError("Expected a regular file without extra hard links.")

    # Prepare and validate the payload for a write.
    def file_bytes(content: str) -> bytes:
        # Encode the input so the limit is measured in bytes.
        data = content.encode("utf-8")
        # Compare the payload size with the configured limit.
        if len(data) > MAX_BYTES:
            # Stop the operation when the content exceeds the size limit.
            raise ValueError("File exceeds the 2 MiB text limit.")
        # Return the validated bytes to the caller.
        return data

    # Create a fresh file inside an already-open parent directory.
    def write_new(parent_fd: int, name: str, data: bytes, mode: int = 0o600) -> None:
        # Require an unused name and refuse to follow a symbolic link.
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | no_follow | binary_mode
        # Create the file with owner-only access before writing.
        fd = os.open(name, flags, 0o600, dir_fd=parent_fd)
        # Set up cleanup for the operation that follows.
        try:
            # Wrap the descriptor as a binary writer that closes automatically.
            with os.fdopen(fd, "wb") as file:
                # Write the encoded content to the new file.
                file.write(data)
                # Set permissions through the open file descriptor.
                if not windows:
                    os.fchmod(file.fileno(), mode)
        # Handle a failure or interruption so the unfinished file can be removed.
        except BaseException:
            # Permanently remove the validated file entry from its parent directory.
            os.unlink(name, dir_fd=parent_fd)
            # Propagate the original error after cleanup succeeds.
            raise

    return target, regular_file, file_bytes, write_new
