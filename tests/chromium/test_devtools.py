"""Tests for the DevTools client, with a fake Chromium at the other end of the pipe."""

import asyncio
import json
import os
from collections.abc import AsyncIterator

import pytest

from kiosk.chromium import devtools
from kiosk.chromium.devtools import DevTools, DevToolsError, Message


class FakeChromium:
    """Reads the commands, and sends what the test wants."""

    def __init__(self, read_fd: int, write_fd: int) -> None:
        self._read_fd = read_fd
        self._write_fd = write_fd

    async def receive(self) -> Message:
        data = await asyncio.to_thread(os.read, self._read_fd, 65536)
        assert data.endswith(b"\0")
        return json.loads(data[:-1])

    def send(self, *messages: Message) -> None:
        data = b"".join(json.dumps(message).encode() + b"\0" for message in messages)
        os.write(self._write_fd, data)

    def stop(self) -> None:
        if self._read_fd:
            os.close(self._read_fd)
            os.close(self._write_fd)
        self._read_fd = 0


@pytest.fixture
async def connection() -> AsyncIterator[tuple[DevTools, FakeChromium]]:
    command_read, command_write = os.pipe()
    answer_read, answer_write = os.pipe()
    chromium = FakeChromium(command_read, answer_write)
    async with asyncio.TaskGroup() as tasks:
        client = DevTools(tasks)
        await client.connect(answer_read, command_write)
        yield client, chromium
        chromium.stop()


type Connection = tuple[DevTools, FakeChromium]


async def test_returns_the_answer_to_each_command(connection: Connection) -> None:
    client, chromium = connection
    first = asyncio.create_task(client.send("Page.reload", session="tab"))
    assert await chromium.receive() == {
        "id": 1,
        "method": "Page.reload",
        "params": {},
        "sessionId": "tab",
    }
    second = asyncio.create_task(client.send("Page.navigate", {"url": "x"}))
    assert await chromium.receive() == {
        "id": 2,
        "method": "Page.navigate",
        "params": {"url": "x"},
    }
    chromium.send({"id": 2, "result": {"n": 2}}, {"id": 1, "result": {"n": 1}})
    assert await first == {"n": 1}
    assert await second == {"n": 2}


async def test_reports_an_error(connection: Connection) -> None:
    client, chromium = connection
    chromium.send({"id": 1, "error": {"code": -32000, "message": "No such tab"}})
    command = asyncio.create_task(client.send("Page.reload"))
    with pytest.raises(DevToolsError, match=r"Page\.reload: No such tab"):
        await command


async def test_gives_up_without_an_answer(
    connection: Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, chromium = connection
    monkeypatch.setattr(devtools, "TIMEOUT", 0.05)
    with pytest.raises(DevToolsError, match="no answer after"):
        await client.send("Page.reload")
    # An answer that comes too late does no harm.
    chromium.send({"id": 1, "result": {}}, {"id": 2, "result": {"n": 2}})
    assert await client.send("Page.reload") == {"n": 2}


async def test_handler_can_send_commands(connection: Connection) -> None:
    client, chromium = connection
    results = asyncio.Queue()

    async def handler(params: Message) -> None:
        results.put_nowait((params, await client.send("Page.reload")))

    client.on("Target.targetCrashed", handler)
    chromium.send(
        {"method": "Target.somethingElse", "params": {}},
        {"method": "Target.targetCrashed", "params": {"targetId": "tab"}},
    )
    assert (await chromium.receive())["method"] == "Page.reload"
    chromium.send({"id": 1, "result": {"n": 1}})
    assert await results.get() == ({"targetId": "tab"}, {"n": 1})


async def test_failing_command_in_a_handler_is_logged(
    connection: Connection, caplog: pytest.LogCaptureFixture
) -> None:
    client, chromium = connection

    async def handler(_params: Message) -> None:
        await client.send("Page.reload")

    client.on("Target.targetCrashed", handler)
    chromium.send({"method": "Target.targetCrashed", "params": {}})
    await chromium.receive()
    chromium.send(
        {"id": 1, "error": {"message": "No such tab"}}, {"id": 2, "result": {}}
    )
    await client.send("Page.reload")
    assert caplog.messages == ["Page.reload: No such tab"]


async def test_commands_fail_when_chromium_stops(connection: Connection) -> None:
    client, chromium = connection
    command = asyncio.create_task(client.send("Page.reload"))
    await chromium.receive()
    chromium.stop()
    with pytest.raises(DevToolsError, match="Chromium has stopped"):
        await command
    with pytest.raises(DevToolsError, match="Chromium has stopped"):
        await client.send("Page.reload")
