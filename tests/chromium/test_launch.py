"""Tests for starting Chromium."""

import asyncio
from unittest.mock import AsyncMock

import pytest

from kiosk.chromium import launch
from kiosk.context import KioskError


async def test_start_watches_chromium(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chromium = await asyncio.create_subprocess_exec("sh", "-c", "exit 5")
    monkeypatch.setattr(launch, "start_process", AsyncMock(return_value=chromium))

    error = pytest.RaisesExc(KioskError, match="exited unexpectedly with exit code 5")
    with pytest.RaisesGroup(error):
        async with asyncio.TaskGroup() as tasks:
            await launch.start("http://ha.test/", tasks)
