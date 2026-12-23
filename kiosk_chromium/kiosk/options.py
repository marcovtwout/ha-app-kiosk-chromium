"""App options, passed on by run.sh as environment variables."""

import os
from dataclasses import dataclass
from urllib.parse import urlsplit

from .context import KioskError


@dataclass(frozen=True)
class Options:
    """The app options. The Supervisor has already checked them against the schema."""

    start_url: str
    display_device: str
    display_rotation: str
    display_scale: str


def from_environment() -> Options:
    """Read the options. Only http and https are allowed as start URL."""
    options = Options(
        start_url=os.environ["KIOSK_START_URL"],
        display_device=os.environ["KIOSK_DISPLAY_DEVICE"],
        display_rotation=os.environ["KIOSK_DISPLAY_ROTATION"],
        display_scale=os.environ["KIOSK_DISPLAY_SCALE"],
    )
    if not is_web_url(options.start_url):
        raise KioskError("Option start_url must start with http:// or https://")
    return options


def is_web_url(url: str) -> bool:
    """Other schemes give access to files and to settings of Chromium."""
    return urlsplit(url).scheme in ("http", "https")
