"""The display: rotation and scale."""

from ..options import Options
from ..process import run


class Display:
    """The display from the options."""

    def __init__(self, options: Options) -> None:
        self._options = options

    async def configure(self) -> None:
        """Enable the output of the display, with the rotation and scale from the options."""
        options = self._options
        await run(
            "wlr-randr",
            *("--output", options.display_device, "--on"),
            *("--transform", options.display_rotation),
            *("--scale", options.display_scale),
        )
