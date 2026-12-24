"""The on-screen keyboard (squeekboard): control and state. It appears by itself."""

import asyncio
import logging
from collections.abc import Callable

from ..process import run

log = logging.getLogger(__name__)

# The interface that squeekboard has on D-Bus.
NAME = "sm.puri.OSK0"
PATH = "/sm/puri/OSK0"


class Keyboard:
    """The on-screen keyboard."""

    def __init__(self, publish: Callable[[str, str], None]) -> None:
        self._publish = publish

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

    async def watch(self) -> None:
        """Follow the keyboard, also when it appears or disappears by itself."""
        process = await asyncio.create_subprocess_exec(
            *("gdbus", "monitor", "--session", "--dest", NAME, "--object-path", PATH),
            stdout=asyncio.subprocess.PIPE,
        )
        async for line in process.stdout:
            if b"'Visible': <true>" in line:
                self._publish("keyboard", "ON")
            elif b"'Visible': <false>" in line:
                self._publish("keyboard", "OFF")
            elif b"is owned by" in line:
                log.info("The on-screen keyboard has started")
                self._publish("keyboard", "OFF")
            elif b"does not have an owner" in line:
                log.info("The on-screen keyboard is not running")
                self._publish("keyboard", "OFF")
        log.warning("Cannot follow the on-screen keyboard any more")
