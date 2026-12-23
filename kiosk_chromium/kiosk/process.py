"""Run other programs."""

import asyncio

from .context import KioskError


async def run(*command: str) -> None:
    """Run a program without a shell. Its error messages go to the log of the app."""
    process = await asyncio.create_subprocess_exec(
        *command, stdout=asyncio.subprocess.DEVNULL
    )
    if code := await process.wait():
        raise KioskError(f"{command[0]} failed with exit code {code}")
