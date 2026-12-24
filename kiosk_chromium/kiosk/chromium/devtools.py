"""Control Chromium with the Chrome DevTools Protocol (CDP).

The messages are JSON and end with a null byte. They go through a pipe, so there is no open
network port. https://chromedevtools.github.io/devtools-protocol/
"""

import asyncio
import json
import logging
import os
from collections.abc import Awaitable, Callable
from typing import Any

from ..context import KioskError

log = logging.getLogger(__name__)

TIMEOUT = 30
MAX_MESSAGE_SIZE = 16 * 1024 * 1024

type Message = dict[str, Any]
type Handler = Callable[[Message], Awaitable[None]]


class DevToolsError(KioskError):
    """A command to Chromium failed."""


class DevTools:
    """The connection with Chromium: sends commands, and passes events on to their handler."""

    def __init__(self, tasks: asyncio.TaskGroup) -> None:
        self._tasks = tasks
        self._handlers: dict[str, Handler] = {}
        # Commands that wait for an answer, by message id.
        self._waiting: dict[int, asyncio.Future[Message]] = {}
        self._last_id = 0

    async def connect(self, read_fd: int, write_fd: int) -> None:
        """Open the pipe and start reading."""
        self._reader = asyncio.StreamReader(limit=MAX_MESSAGE_SIZE)
        await asyncio.get_running_loop().connect_read_pipe(
            lambda: asyncio.StreamReaderProtocol(self._reader), os.fdopen(read_fd, "rb")
        )
        self._writer = os.fdopen(write_fd, "wb", buffering=0)
        self._tasks.create_task(self._read_loop())

    def on(self, event: str, handler: Handler) -> None:
        """Call this handler every time that the event happens."""
        self._handlers[event] = handler

    async def send(
        self, method: str, params: Message | None = None, session: str = ""
    ) -> Message:
        """Send a command and return the result. The session is the tab that it is meant for."""
        self._last_id += 1
        message_id = self._last_id
        message = {"id": message_id, "method": method, "params": params or {}}
        if session:
            message["sessionId"] = session

        self._waiting[message_id] = asyncio.get_running_loop().create_future()
        try:
            self._writer.write(json.dumps(message).encode() + b"\0")
            async with asyncio.timeout(TIMEOUT):
                answer = await self._waiting[message_id]
        except TimeoutError:
            raise DevToolsError(
                f"{method}: no answer after {TIMEOUT} seconds"
            ) from None
        except BrokenPipeError:
            raise DevToolsError(f"{method}: Chromium has stopped") from None
        finally:
            del self._waiting[message_id]

        if "error" in answer:
            raise DevToolsError(f"{method}: {answer['error']['message']}")
        return answer["result"]

    async def _read_loop(self) -> None:
        """Read messages until Chromium stops.

        Each event is handled in its own task, because the handler may send commands: this loop
        has to read the answers.
        """
        while True:
            try:
                data = await self._reader.readuntil(b"\0")
            except asyncio.IncompleteReadError:
                break

            message = json.loads(data[:-1])
            if "id" in message:
                self._pass_on_answer(message["id"], message)
            elif message["method"] in self._handlers:
                self._tasks.create_task(self._handle(message))

        for message_id in self._waiting:
            self._pass_on_answer(
                message_id, {"error": {"message": "Chromium has stopped"}}
            )

    def _pass_on_answer(self, message_id: int, answer: Message) -> None:
        """Give the answer to the command that waits for it. It may have given up already."""
        waiting = self._waiting.get(message_id)
        if waiting and not waiting.done():
            waiting.set_result(answer)

    async def _handle(self, message: Message) -> None:
        """Run the handler of an event. A command that fails does not stop the kiosk."""
        try:
            await self._handlers[message["method"]](message["params"])
        except DevToolsError as err:
            log.warning("%s", err)
