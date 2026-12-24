"""Tests for the commands from Home Assistant."""

from typing import Any
from unittest.mock import AsyncMock, call

import pytest

from kiosk.commands import handle_command
from kiosk.context import Context, KioskError
from kiosk.mqtt.discovery import discovery_payload


@pytest.fixture
def ctx() -> Context:
    return Context(display=AsyncMock())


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
    values = {"switch": "ON"}
    for name, entity in discovery_payload()["components"].items():
        await handle_command(ctx, name, values[entity["platform"]])
    assert caplog.messages == []


async def test_failing_command_is_logged(
    ctx: Context, caplog: pytest.LogCaptureFixture
) -> None:
    ctx.display.turn_on.side_effect = KioskError("No display")
    await handle_command(ctx, "display", "ON")
    assert caplog.messages == ["Command for display failed: No display"]
