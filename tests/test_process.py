"""Tests for running other programs."""

import pytest

from kiosk.context import KioskError
from kiosk.process import run


async def test_run() -> None:
    await run("true")


async def test_run_reports_a_failure() -> None:
    with pytest.raises(KioskError, match="sh failed with exit code 3"):
        await run("sh", "-c", "exit 3")
