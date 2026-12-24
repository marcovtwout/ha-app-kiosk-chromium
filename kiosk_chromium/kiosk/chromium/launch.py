"""Start Chromium: wait for Home Assistant, clean the profile and run the program."""

import asyncio
import logging

from ..context import KioskError
from .flags import PROFILE, build_flags

log = logging.getLogger(__name__)

# After a power failure, Home Assistant may need more time than the kiosk.
WAIT_SECONDS = 300


async def wait_for_url(url: str) -> None:
    """Wait until the start URL answers, so that Chromium does not start with an error page.

    Any answer is good, also "not found". Only a server error (5xx) is not: a proxy gives
    that while Home Assistant is still starting.
    """
    log.info("Waiting up to %d seconds for the start URL", WAIT_SECONDS)
    process = await asyncio.create_subprocess_exec(
        "curl",
        "--silent",
        "--globoff",  # no special meaning for [] and {} in the URL
        *("--output", "/dev/null"),
        *("--write-out", "%{http_code} %{errormsg}"),
        *("--max-time", "10"),  # of one attempt
        *("--retry", str(WAIT_SECONDS)),  # high enough: the time limit ends the retries
        *("--retry-delay", "1"),
        *("--retry-max-time", str(WAIT_SECONDS)),
        "--retry-all-errors",
        url,
        stdout=asyncio.subprocess.PIPE,
    )
    output, _ = await process.communicate()

    status, _, error = output.decode().partition(" ")
    if process.returncode != 0:
        raise KioskError(
            f"No answer from the start URL after {WAIT_SECONDS} seconds: {error}"
        )
    if status.startswith("5"):
        raise KioskError(f"The start URL still gives server error {status}")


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
