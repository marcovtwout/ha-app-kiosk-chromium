"""Tests for the start and stop of the kiosk."""

import asyncio
import os
import signal

import pytest

from kiosk import __main__ as kiosk_main
from kiosk.context import KioskError


def test_stop_signal_is_a_normal_stop(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    real_run = kiosk_main.run

    async def run_and_stop() -> None:
        asyncio.get_running_loop().call_later(
            0.05, os.kill, os.getpid(), signal.SIGTERM
        )
        await real_run()

    monkeypatch.setattr(kiosk_main, "run", run_and_stop)
    with caplog.at_level("INFO"):
        assert kiosk_main.main() == 0
    assert caplog.messages == ["Kiosk started", "Stopping"]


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
