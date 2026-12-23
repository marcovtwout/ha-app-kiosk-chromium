"""Tests for the display, without real programs."""

from unittest.mock import AsyncMock

import pytest

from kiosk.devices import display as display_module
from kiosk.devices.display import Display
from kiosk.options import Options

CONFIGURE = "wlr-randr --output HDMI-A-1 --on --transform 90 --scale 1.5"


async def test_configure(monkeypatch: pytest.MonkeyPatch) -> None:
    run = AsyncMock()
    monkeypatch.setattr(display_module, "run", run)
    options = Options(
        start_url="http://localhost/",
        display_device="HDMI-A-1",
        display_rotation="90",
        display_scale="1.5",
    )
    await Display(options).configure()
    assert " ".join(run.await_args.args) == CONFIGURE
