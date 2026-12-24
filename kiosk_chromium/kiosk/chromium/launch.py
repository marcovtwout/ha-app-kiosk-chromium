"""Start Chromium: wait for Home Assistant, clean the profile and run the program."""

import asyncio
import logging
import os
from collections.abc import Callable

from ..context import KioskError
from .devtools import DevTools
from .flags import PROFILE, build_flags
from .main_tab import MainTab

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


async def start(
    url: str, tasks: asyncio.TaskGroup, on_url: Callable[[str], None]
) -> MainTab:
    """Start Chromium with this page, connect to it and return its tab."""
    clean_profile()
    process, read_fd, write_fd = await start_process(build_flags(url))
    tasks.create_task(watch_process(process))

    devtools = DevTools(tasks)
    await devtools.connect(read_fd, write_fd)

    tab = MainTab(devtools, on_url)
    await tab.attach()
    return tab


def clean_profile() -> None:
    """Remove old locks from the profile.

    They stay behind when the app stops, because Chromium does not get the time to clean up.
    Chromium then thinks that the profile is in use on another computer, and refuses to start.
    """
    for lock in PROFILE.glob("Singleton*"):
        lock.unlink()


async def start_process(
    flags: list[str],
) -> tuple[asyncio.subprocess.Process, int, int]:
    """Run the program. The sandbox stays on: when it does not work, Chromium stops.

    Also returns the file descriptors to read from Chromium and to write to it. Chromium itself
    always reads commands from 3 and writes answers to 4.
    """
    commands_read, commands_write = os.pipe()
    answers_read, answers_write = os.pipe()

    def set_pipe() -> None:
        os.dup2(commands_read, 3)
        os.dup2(answers_write, 4)

    log.info("Starting Chromium")
    process = await asyncio.create_subprocess_exec(
        "chromium", *flags, pass_fds=(3, 4), preexec_fn=set_pipe
    )

    # Only Chromium has these ends now, so reading stops when Chromium stops.
    os.close(commands_read)
    os.close(answers_write)
    return process, answers_read, commands_write


async def watch_process(process: asyncio.subprocess.Process) -> None:
    """Wait until Chromium stops. That is always an error: a normal stop cancels this task."""
    code = await process.wait()
    raise KioskError(f"Chromium exited unexpectedly with exit code {code}")
