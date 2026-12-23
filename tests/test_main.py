"""Tests for the start and stop of the kiosk."""

import asyncio
import os
import signal
from unittest.mock import AsyncMock, Mock

import pytest

from kiosk import __main__ as kiosk_main
from kiosk.context import KioskError


def test_stop_signal_is_a_normal_stop(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def turn_on(_display: object) -> None:
        os.kill(os.getpid(), signal.SIGTERM)
        await asyncio.sleep(5)

    monkeypatch.setattr(kiosk_main, "from_environment", Mock())
    monkeypatch.setattr(kiosk_main.Display, "configure", AsyncMock())
    monkeypatch.setattr(kiosk_main.Display, "turn_on", turn_on)
    with caplog.at_level("INFO"):
        assert kiosk_main.main() == 0
    assert caplog.messages == ["Stopping"]


@pytest.mark.parametrize(
    ("error", "message", "has_traceback"),
    [
        (KioskError("No display"), "No display", False),
        (ValueError("bug"), "Unexpected error", True),
        # As a task group passes it on.
        (ExceptionGroup("tasks", [KioskError("Crash")]), "Crash", False),
    ],
)
def test_error_gives_exit_code_1(
    error: Exception,
    message: str,
    has_traceback: bool,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def fail() -> None:
        raise error

    monkeypatch.setattr(kiosk_main, "run", fail)
    assert kiosk_main.main() == 1
    assert caplog.messages == [message]
    assert bool(caplog.records[0].exc_info) is has_traceback
