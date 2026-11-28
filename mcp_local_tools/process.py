"""Collect a bounded prefix of a child process's output without spooling to disk."""

import os
import signal
import subprocess
from contextlib import suppress

import anyio


async def capture(argv, *, cwd=None, env=None, timeout, limit, merge_errors=False):
    process = await anyio.open_process(
        argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT if merge_errors else subprocess.DEVNULL,
        start_new_session=os.name == "posix",
    )
    prefix = bytearray()
    truncated = False
    try:
        with anyio.move_on_after(timeout) as deadline:
            async for chunk in process.stdout:
                remaining = limit - len(prefix)
                prefix.extend(chunk[:remaining])
                truncated |= len(chunk) > remaining
            await process.wait()
        return bytes(prefix), truncated, None if deadline.cancel_called else process.returncode
    finally:
        with anyio.CancelScope(shield=True):
            if process.returncode is None or deadline.cancel_called:
                with suppress(ProcessLookupError):
                    if os.name == "posix":
                        os.killpg(process.pid, signal.SIGKILL)
                    else:
                        process.kill()
            await process.stdout.aclose()
            await process.aclose()
