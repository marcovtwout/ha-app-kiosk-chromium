"""Shared definitions for all modules."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .chromium.main_tab import MainTab
    from .devices.display import Display
    from .devices.keyboard import Keyboard
    from .options import Options


class KioskError(Exception):
    """An expected error, with a message that is clear without a traceback."""


@dataclass
class Context:
    """The parts of the kiosk that a command from Home Assistant can use."""

    options: Options
    display: Display
    keyboard: Keyboard
    tab: MainTab
