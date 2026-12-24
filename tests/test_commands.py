"""Tests for the commands from Home Assistant."""

from typing import Any
from unittest.mock import AsyncMock, call

import pytest

from kiosk.commands import handle_command
from kiosk.context import Context, KioskError
from kiosk.mqtt.discovery import discovery_payload
from kiosk.options import Options


@pytest.fixture
def ctx() -> Context:
    options = Options(
        start_url="http://ha.test/start/0",
        display_device="DP-1",
        display_rotation="normal",
        display_scale="1",
    )
    return Context(options, display=AsyncMock(), keyboard=AsyncMock(), tab=AsyncMock())


@pytest.mark.parametrize(
    ("value", "expected"), [("ON", call.turn_on()), ("OFF", call.turn_off())]
)
async def test_display_command(value: str, expected: Any, ctx: Context) -> None:
    await handle_command(ctx, "display", value)
    assert ctx.display.mock_calls == [expected]


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("display", "on"),
        ("display", ""),
        ("reload", ""),
        ("keyboard", ""),
        ("volume", "10"),
    ],
)
async def test_unknown_command(
    name: str, value: str, ctx: Context, caplog: pytest.LogCaptureFixture
) -> None:
    await handle_command(ctx, name, value)
    assert caplog.messages == [f"Unknown command for {name}: {value!r}"]


async def test_every_entity_has_a_command(
    ctx: Context, caplog: pytest.LogCaptureFixture
) -> None:
    values = {"switch": "ON", "text": "/page", "button": "PRESS"}
    for name, entity in discovery_payload()["components"].items():
        await handle_command(ctx, name, values[entity["platform"]])
    assert caplog.messages == []


async def test_failing_command_is_logged(
    ctx: Context, caplog: pytest.LogCaptureFixture
) -> None:
    ctx.display.turn_on.side_effect = KioskError("No display")
    await handle_command(ctx, "display", "ON")
    assert caplog.messages == ["Command for display failed: No display"]


async def test_url_command(ctx: Context) -> None:
    await handle_command(ctx, "url", "/cameras")
    ctx.tab.navigate.assert_awaited_once_with("http://ha.test/cameras")


async def test_url_command_refuses_other_urls(
    ctx: Context, caplog: pytest.LogCaptureFixture
) -> None:
    await handle_command(ctx, "url", "file:///etc/passwd")
    ctx.tab.navigate.assert_not_called()
    assert "Only http and https URLs are allowed" in caplog.text


async def test_home_command(ctx: Context) -> None:
    await handle_command(ctx, "home", "PRESS")
    ctx.tab.navigate.assert_awaited_once_with("http://ha.test/start/0")


async def test_reload_command(ctx: Context) -> None:
    await handle_command(ctx, "reload", "PRESS")
    ctx.tab.reload.assert_awaited_once_with()


@pytest.mark.parametrize(("value", "visible"), [("ON", True), ("OFF", False)])
async def test_keyboard_command(value: str, visible: bool, ctx: Context) -> None:
    await handle_command(ctx, "keyboard", value)
    ctx.keyboard.set_visible.assert_awaited_once_with(visible)
