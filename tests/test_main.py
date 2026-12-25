"""Tests for the start and stop of the kiosk."""

import asyncio
import os
import signal
from types import SimpleNamespace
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


@pytest.fixture
def fakes(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Replace all parts of the kiosk, to test only how run() connects them."""
    fakes = SimpleNamespace(
        options=Mock(start_url="http://ha.test/"),
        display=AsyncMock(),
        keyboard=AsyncMock(),
        launch=AsyncMock(),
        mqtt=Mock(),
    )
    for name, result in (
        ("from_environment", fakes.options),
        ("load_broker", "a broker"),
        ("MqttClient", fakes.mqtt),
        ("Keyboard", fakes.keyboard),
        ("Display", fakes.display),
    ):
        monkeypatch.setattr(kiosk_main, name, Mock(return_value=result))
    monkeypatch.setattr(kiosk_main, "launch", fakes.launch)
    return fakes


async def test_run_starts_all_parts(fakes: SimpleNamespace) -> None:
    await kiosk_main.run()
    fakes.display.configure.assert_awaited_once()
    fakes.display.turn_on.assert_awaited_once()
    fakes.launch.wait_for_url.assert_awaited_once_with("http://ha.test/")
    fakes.launch.start.assert_awaited_once()
    fakes.keyboard.watch.assert_awaited_once()
    fakes.display.watch.assert_awaited_once()
    fakes.display.wake_on_touch.assert_awaited_once()


async def test_run_connects_the_parts(fakes: SimpleNamespace) -> None:
    fakes.mqtt.start.side_effect = lambda on_command: on_command("reload", "PRESS")
    await kiosk_main.run()
    fakes.launch.start.return_value.reload.assert_awaited_once()

    # Without the part after "?": it may contain a login code.
    on_url = fakes.launch.start.await_args.kwargs["on_url"]
    on_url("http://ha.test/page?code=secret")
    fakes.mqtt.publish.assert_called_once_with("url", "http://ha.test/page")

    kiosk_main.Keyboard.assert_called_once_with(fakes.mqtt.publish)
    kiosk_main.Display.assert_called_once_with(
        fakes.options, fakes.mqtt.publish, on_enabled=fakes.keyboard.restart
    )


async def test_run_without_a_broker(fakes: SimpleNamespace) -> None:
    kiosk_main.load_broker.return_value = None
    await kiosk_main.run()
    fakes.launch.start.assert_awaited_once()
    fakes.mqtt.start.assert_not_called()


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
