"""The display: rotation, scale, turning it on and off, and waking it with a touch.

It can be off in two ways. In standby, the output is still enabled: wlopm turns it on and off.
When the monitor disconnects, labwc disables the output: wlr-randr enables it again.

Only the kernel (/sys) tells whether the display is really on. A command that succeeds is no proof.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path

from ..context import KioskError
from ..options import Options
from ..process import run

log = logging.getLogger(__name__)

SYSFS = Path("/sys/class/drm")
ATTEMPTS = 20
STABLE_SECONDS = 3


class Display:
    """The display from the options."""

    def __init__(
        self,
        options: Options,
        publish: Callable[[str, str], None],
        on_enabled: Callable[[], Awaitable[None]],
    ) -> None:
        self._options = options
        self._publish = publish
        self._on_enabled = on_enabled  # called every time that the output is enabled
        self._lock = asyncio.Lock()  # turning on and off wait for each other
        self._last_on: bool | None = None  # the last known state; None: not known yet
        self._wanted_on = True  # what the last command asked for

    def _read(self, name: str) -> str:
        """Read a property of the display from the kernel."""
        paths = list(SYSFS.glob(f"card*-{self._options.display_device}/{name}"))
        if len(paths) != 1:
            raise KioskError(
                f"Cannot read the status of display {self._options.display_device}"
            )
        return paths[0].read_text(encoding="ascii").strip()

    def is_on(self) -> bool:
        """Return whether the display is really on, according to the kernel."""
        return self._read("enabled") == "enabled" and self._read("dpms") == "On"

    async def configure(self) -> None:
        """Enable the output of the display, with the rotation and scale from the options.

        Needed at the start and when the monitor returns: labwc never enables an output by itself.
        """
        options = self._options
        await run(
            "wlr-randr",
            *("--output", options.display_device, "--on"),
            *("--transform", options.display_rotation),
            *("--scale", options.display_scale),
        )
        await self._on_enabled()

    async def turn_on(self) -> None:
        """Turn the display on, and check until it stays on.

        Some monitors disconnect once more while they wake up, and labwc then disables the output.
        Turning the display on once is not enough for those.

        Report the display as soon as it is on, and not at the end: the switch in Home Assistant jumps
        back when it gets no answer within 2 seconds.
        """
        async with self._lock:
            self._wanted_on = True
            stable = 0
            for _ in range(ATTEMPTS):
                if self.is_on():
                    stable += 1
                else:
                    stable = 0
                    await self._try_to_turn_on()

                if self.is_on():
                    self._report(True)
                if stable == STABLE_SECONDS:
                    return
                await asyncio.sleep(1)

            self._report(self.is_on())
            raise KioskError(
                f"Display {self._options.display_device} did not turn on after {ATTEMPTS} attempts"
            )

    async def _try_to_turn_on(self) -> None:
        """Turn the display on once.

        An error is not fatal: the monitor may be disconnected for a moment, and the next attempt
        can still work.
        """
        display = self._options.display_device
        try:
            if self._read("enabled") == "enabled":
                await run("wlopm", "--on", display)
            else:
                await self.configure()
        except KioskError as err:
            log.info("%s, trying again", err)

    async def turn_off(self) -> None:
        """Turn the display off. It stays off until someone turns it on."""
        async with self._lock:
            self._wanted_on = False
            if self.is_on():
                await run("wlopm", "--off", self._options.display_device)
            self._report(self.is_on())

    def _report(self, on: bool) -> None:
        """Remember the state of the display. When it is new, log it and tell Home Assistant."""
        if on == self._last_on:
            return
        self._last_on = on
        log.info(
            "Display %s is %s", self._options.display_device, "on" if on else "off"
        )
        self._publish("display", "ON" if on else "OFF")

    async def watch(self) -> None:
        """Follow the display. Its state also changes with the monitor's own button or a loose cable.

        - Some monitors disconnect for a moment in standby, so a new state only counts when it stays.
        - labwc does not turn the display back on when the monitor returns, so this function does.
        """
        changed = 0
        while True:
            await asyncio.sleep(1)
            if self._lock.locked():
                continue  # A command is busy, and reports the new state itself.

            on = self.is_on()
            changed = changed + 1 if on != self._last_on else 0
            if changed == STABLE_SECONDS:
                self._report(on)

            if not on and self._wanted_on and self._read("status") == "connected":
                try:
                    await self.turn_on()
                except KioskError as err:
                    log.error("%s", err)

    async def wake_on_touch(self) -> None:
        """Turn the display on at a touch or mouse movement, when it is off.

        labwc does not do this by itself. swayidle tells when someone uses the display again.
        The first touch only wakes the display: it does not press a button on the page.
        """
        process = await asyncio.create_subprocess_exec(
            "swayidle",
            # After 1 second without input ("true" does nothing), print a line at the next input.
            *("timeout", "1", "true", "resume", "echo input"),
            stdout=asyncio.subprocess.PIPE,
        )
        async for _ in process.stdout:
            if self.is_on():
                continue
            log.info("Waking the display")
            try:
                await self.turn_on()
            except KioskError as err:
                log.error("%s", err)
        log.warning("swayidle has stopped: a touch does not wake the display any more")
