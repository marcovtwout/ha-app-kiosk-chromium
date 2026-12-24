"""Tests for starting Chromium."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from kiosk.chromium import launch
from kiosk.context import KioskError


def test_clean_profile_removes_only_the_locks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(launch, "PROFILE", tmp_path)
    (tmp_path / "Default").mkdir()
    # Chromium uses links to something that does not exist (any more).
    (tmp_path / "SingletonLock").symlink_to("old-container-42")
    (tmp_path / "SingletonSocket").symlink_to("/tmp/gone/SingletonSocket")
    launch.clean_profile()
    assert [path.name for path in tmp_path.iterdir()] == ["Default"]


def test_clean_profile_without_a_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(launch, "PROFILE", tmp_path / "missing")
    launch.clean_profile()


async def test_start_cleans_the_profile_and_watches_chromium(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chromium = await asyncio.create_subprocess_exec("sh", "-c", "exit 5")
    clean_profile = Mock()
    monkeypatch.setattr(launch, "clean_profile", clean_profile)
    monkeypatch.setattr(launch, "start_process", AsyncMock(return_value=chromium))

    error = pytest.RaisesExc(KioskError, match="exited unexpectedly with exit code 5")
    with pytest.RaisesGroup(error):
        async with asyncio.TaskGroup() as tasks:
            await launch.start("http://ha.test/", tasks)
    clean_profile.assert_called_once()
