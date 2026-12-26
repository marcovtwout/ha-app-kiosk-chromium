"""The on-screen keyboard (squeekboard): start, control and state. It appears by itself."""

import asyncio
import logging
import os
from collections.abc import Callable

from ..process import run

log = logging.getLogger(__name__)

# The interface that squeekboard has on D-Bus.
NAME = "sm.puri.OSK0"
PATH = "/sm/puri/OSK0"

VISIBLE_SECONDS = 1


class Keyboard:
    """The on-screen keyboard."""

    def __init__(self, publish: Callable[[str, str], None]) -> None:
        self._publish = publish
        self._process: asyncio.subprocess.Process | None = None
        self._report_later: asyncio.TimerHandle | None = None

    async def restart(self) -> None:
        """Start the keyboard. When it is already running, stop it first.

        squeekboard remembers the output of a monitor that was away, and crashes when it uses that.
        """
        if self._process and self._process.returncode is None:
            self._process.terminate()
            await self._process.wait()
        dark = {"GTK_THEME": "Adwaita:dark"}
        self._process = await asyncio.create_subprocess_exec(
            "squeekboard", env=os.environ | dark
        )

    async def set_visible(self, visible: bool) -> None:
        """Show or hide the keyboard. After hiding, it appears again at the next text field."""
        await run(
            "dbus-send",
            "--session",
            "--print-reply",  # wait for the answer, to notice an error
            f"--dest={NAME}",
            PATH,
            f"{NAME}.SetVisible",
            f"boolean:{str(visible).lower()}",
        )

    def _report(self, visible: bool) -> None:
        """Tell Home Assistant whether the keyboard is visible.

        squeekboard shows itself for a moment at every start, so "visible" only counts when it stays.
        """
        if self._report_later:
            self._report_later.cancel()
        if visible:
            self._report_later = asyncio.get_running_loop().call_later(
                VISIBLE_SECONDS, self._publish, "keyboard", "ON"
            )
        else:
            self._publish("keyboard", "OFF")

    async def watch(self) -> None:
        """Follow the keyboard, also when it appears or disappears by itself."""
        process = await asyncio.create_subprocess_exec(
            *("gdbus", "monitor", "--session", "--dest", NAME, "--object-path", PATH),
            stdout=asyncio.subprocess.PIPE,
        )
        async for line in process.stdout:
            if b"'Visible': <true>" in line:
                self._report(True)
            elif b"'Visible': <false>" in line:
                self._report(False)
            elif b"is owned by" in line:
                log.info("The on-screen keyboard has started")
                self._report(False)
            elif b"does not have an owner" in line:
                log.info("The on-screen keyboard is not running")
                self._report(False)
        log.warning("Cannot follow the on-screen keyboard any more")
