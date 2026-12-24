"""Tests for starting Chromium."""

import asyncio
import os
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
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


class FakeServer:
    """A web server that gives the statuses in this list. The last one is repeated."""

    def __init__(self) -> None:
        self.statuses = [200]
        self.requests = 0
        self.url = ""

    async def answer(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        await reader.readuntil(b"\r\n\r\n")
        status = self.statuses[min(self.requests, len(self.statuses) - 1)]
        self.requests += 1
        writer.write(f"HTTP/1.1 {status} Test\r\nContent-Length: 0\r\n\r\n".encode())
        await writer.drain()
        writer.close()


@pytest.fixture
async def server(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[FakeServer]:
    monkeypatch.setattr(launch, "WAIT_SECONDS", 2)
    fake = FakeServer()
    async with await asyncio.start_server(fake.answer, "127.0.0.1", 0) as listener:
        port = listener.sockets[0].getsockname()[1]
        fake.url = f"http://127.0.0.1:{port}/dashboard?view=[1]"
        yield fake


@pytest.mark.parametrize("status", [200, 302, 401, 404])
async def test_wait_for_url_accepts_any_answer(server: FakeServer, status: int) -> None:
    server.statuses = [status]
    await launch.wait_for_url(server.url)
    assert server.requests == 1


async def test_wait_for_url_retries_after_a_server_error(server: FakeServer) -> None:
    server.statuses = [502, 200]
    await launch.wait_for_url(server.url)
    assert server.requests == 2


async def test_wait_for_url_gives_up_on_server_errors(server: FakeServer) -> None:
    server.statuses = [502]
    with pytest.raises(KioskError, match="still gives server error 502"):
        await launch.wait_for_url(server.url)
    assert server.requests > 1


async def test_wait_for_url_gives_up_without_an_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(launch, "WAIT_SECONDS", 1)
    # Nothing listens on port 1.
    with pytest.raises(KioskError, match="after 1 seconds: Failed to connect"):
        await launch.wait_for_url("http://127.0.0.1:1/")


async def test_start_process_connects_the_pipe(monkeypatch: pytest.MonkeyPatch) -> None:
    real_start = asyncio.create_subprocess_exec

    def start_cat(_program: str, *_flags: str, **options: Any) -> Any:
        return real_start("sh", "-c", "cat <&3 >&4", **options)

    monkeypatch.setattr(launch.asyncio, "create_subprocess_exec", start_cat)
    process, read_fd, write_fd = await launch.start_process([])
    os.write(write_fd, b"hello")
    assert await asyncio.to_thread(os.read, read_fd, 100) == b"hello"
    os.close(write_fd)
    assert await process.wait() == 0
    assert os.read(read_fd, 100) == b""
    os.close(read_fd)


async def test_start_cleans_the_profile_and_watches_chromium(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chromium = await asyncio.create_subprocess_exec("sh", "-c", "exit 5")
    clean_profile = Mock()
    monkeypatch.setattr(launch, "clean_profile", clean_profile)
    monkeypatch.setattr(
        launch, "start_process", AsyncMock(return_value=(chromium, 0, 0))
    )
    monkeypatch.setattr(launch, "DevTools", Mock(return_value=AsyncMock()))
    monkeypatch.setattr(launch, "MainTab", Mock(return_value=AsyncMock()))

    error = pytest.RaisesExc(KioskError, match="exited unexpectedly with exit code 5")
    with pytest.RaisesGroup(error):
        async with asyncio.TaskGroup() as tasks:
            await launch.start("http://ha.test/", tasks, on_url=Mock())
    clean_profile.assert_called_once()
