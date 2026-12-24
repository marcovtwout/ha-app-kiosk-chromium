"""Run the commands from Home Assistant."""

import logging

from .context import Context, KioskError

log = logging.getLogger(__name__)


async def handle_command(ctx: Context, name: str, value: str) -> None:
    """Run a command from Home Assistant. An error only goes to the log: the kiosk continues."""
    try:
        match name, value:
            case "display", "ON":
                await ctx.display.turn_on()
            case "display", "OFF":
                await ctx.display.turn_off()
            case _:
                log.warning("Unknown command for %s: %.50r", name, value)
    except KioskError as err:
        log.error("Command for %s failed: %s", name, err)
