"""Start Chromium: clean the profile and run the program."""

import asyncio
import logging

from ..context import KioskError
from .flags import PROFILE, build_flags

log = logging.getLogger(__name__)


async def start(url: str, tasks: asyncio.TaskGroup) -> None:
    """Start Chromium with this page."""
    clean_profile()
    process = await start_process(build_flags(url))
    tasks.create_task(watch_process(process))


def clean_profile() -> None:
    """Remove old locks from the profile.

    They stay behind when the app stops, because Chromium does not get the time to clean up.
    Chromium then thinks that the profile is in use on another computer, and refuses to start.
    """
    for lock in PROFILE.glob("Singleton*"):
        lock.unlink()


async def start_process(flags: list[str]) -> asyncio.subprocess.Process:
    """Run the program. The sandbox stays on: when it does not work, Chromium stops."""
    log.info("Starting Chromium")
    return await asyncio.create_subprocess_exec("chromium", *flags)


async def watch_process(process: asyncio.subprocess.Process) -> None:
    """Wait until Chromium stops. That is always an error: a normal stop cancels this task."""
    code = await process.wait()
    raise KioskError(f"Chromium exited unexpectedly with exit code {code}")
