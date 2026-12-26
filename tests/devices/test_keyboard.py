"""Tests for the on-screen keyboard, with a fake D-Bus."""

import asyncio
from typing import Any
from unittest.mock import AsyncMock, Mock, call

import pytest

from kiosk.devices import keyboard as keyboard_module
from kiosk.devices.keyboard import Keyboard

CHANGED = "/sm/puri/OSK0: org.freedesktop.DBus.Properties.PropertiesChanged"


@pytest.mark.parametrize(("visible", "value"), [(True, "true"), (False, "false")])
async def test_set_visible(
    visible: bool, value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = AsyncMock()
    monkeypatch.setattr(keyboard_module, "run", run)
    await Keyboard(Mock()).set_visible(visible)
    assert run.await_args.args[-2:] == (
        "sm.puri.OSK0.SetVisible",
        f"boolean:{value}",
    )


async def test_restart(monkeypatch: pytest.MonkeyPatch) -> None:
    real_start = asyncio.create_subprocess_exec

    def start_fake(program: str, env: dict[str, str]) -> Any:
        assert program == "squeekboard"
        assert env["GTK_THEME"] == "Adwaita:dark"
        return real_start("sleep", "60")

    monkeypatch.setattr(keyboard_module.asyncio, "create_subprocess_exec", start_fake)
    keyboard = Keyboard(Mock())
    await keyboard.restart()
    first = keyboard._process
    await keyboard.restart()
    second = keyboard._process
    assert first.returncode is not None
    assert second.returncode is None

    # After a crash there is nothing to stop.
    second.kill()
    await second.wait()
    await keyboard.restart()
    assert keyboard._process.returncode is None
    keyboard._process.kill()
    await keyboard._process.wait()


async def test_report_only_when_it_stays_visible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """squeekboard shows itself for a moment at every start."""
    monkeypatch.setattr(keyboard_module, "VISIBLE_SECONDS", 0.01)
    publish = Mock()
    keyboard = Keyboard(publish)

    keyboard._report(True)
    keyboard._report(False)
    await asyncio.sleep(0.05)
    assert publish.mock_calls == [call("keyboard", "OFF")]

    keyboard._report(True)
    await asyncio.sleep(0.05)
    assert publish.mock_calls == [call("keyboard", "OFF"), call("keyboard", "ON")]


async def test_watch(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    lines = [
        "Monitoring signals on object /sm/puri/OSK0 owned by sm.puri.OSK0",
        "The name sm.puri.OSK0 does not have an owner",
        "The name sm.puri.OSK0 is owned by :1.5",
        f"{CHANGED} ('sm.puri.OSK0', {{'Visible': <true>}}, @as [])",
        f"{CHANGED} ('sm.puri.OSK0', {{'Visible': <false>}}, @as [])",
        f"{CHANGED} ('sm.puri.OSK0', {{'Visible': <true>}}, @as [])",
        "The name sm.puri.OSK0 does not have an owner",
    ]
    real_start = asyncio.create_subprocess_exec

    def start_fake(*_command: str, **options: Any) -> Any:
        return real_start("printf", "%s\\n", *lines, **options)

    monkeypatch.setattr(keyboard_module.asyncio, "create_subprocess_exec", start_fake)
    keyboard = Keyboard(Mock())
    report = Mock()
    monkeypatch.setattr(keyboard, "_report", report)
    await keyboard.watch()
    states = [False, False, True, False, True, False]
    assert report.mock_calls == [call(state) for state in states]
    assert caplog.messages == [
        "The on-screen keyboard is not running",
        "The on-screen keyboard has started",
        "The on-screen keyboard is not running",
        "Cannot follow the on-screen keyboard any more",
    ]
