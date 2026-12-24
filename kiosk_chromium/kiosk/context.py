"""Shared definitions for all modules."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .devices.display import Display


class KioskError(Exception):
    """An expected error, with a message that is clear without a traceback."""


@dataclass
class Context:
    """The parts of the kiosk that a command from Home Assistant can use."""

    display: Display
