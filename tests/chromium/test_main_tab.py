"""Tests for the main tab, with a fake DevTools client."""

from unittest.mock import AsyncMock, Mock

import pytest

from kiosk.chromium import main_tab
from kiosk.chromium.devtools import DevToolsError, Handler, Message
from kiosk.chromium.main_tab import MainTab

URL = "http://localhost/dashboard?kiosk=1"


class FakeDevTools:
    """Remembers the commands for the tab, and gives the answers in this dictionary."""

    def __init__(self) -> None:
        self.commands: list[tuple[str, Message]] = []
        self.handlers: dict[str, Handler] = {}
        self.answers: dict[str, Message] = {
            "Target.getTargets": {
                "targetInfos": [
                    {"type": "service_worker", "targetId": "worker"},
                    {"type": "page", "targetId": "main"},
                ]
            },
            "Target.attachToTarget": {"sessionId": "session"},
        }

    def on(self, event: str, handler: Handler) -> None:
        self.handlers[event] = handler

    async def send(
        self, method: str, params: Message | None = None, session: str = ""
    ) -> Message:
        assert session == ("session" if method.startswith("Page.") else "")
        self.commands.append((method, params or {}))
        return self.answers.get(method, {})


@pytest.fixture
async def devtools() -> FakeDevTools:
    return FakeDevTools()


@pytest.fixture
async def tab(devtools: FakeDevTools) -> MainTab:
    tab = MainTab(devtools, on_url=Mock())
    await tab.attach()
    assert ("Target.attachToTarget", {"targetId": "main", "flatten": True}) in (
        devtools.commands
    )
    devtools.commands.clear()
    return tab


async def test_attach_without_a_tab(
    devtools: FakeDevTools, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(main_tab.asyncio, "sleep", AsyncMock())
    devtools.answers["Target.getTargets"] = {"targetInfos": []}
    with pytest.raises(DevToolsError, match="did not open a tab"):
        await MainTab(devtools, on_url=Mock()).attach()


async def test_navigate_and_reload(tab: MainTab, devtools: FakeDevTools) -> None:
    await tab.navigate(URL)
    await tab.reload()
    assert devtools.commands == [("Page.navigate", {"url": URL}), ("Page.reload", {})]


async def test_navigate_reports_an_error(tab: MainTab, devtools: FakeDevTools) -> None:
    devtools.answers["Page.navigate"] = {"errorText": "net::ERR_NAME_NOT_RESOLVED"}
    with pytest.raises(DevToolsError, match="ERR_NAME_NOT_RESOLVED"):
        await tab.navigate(URL)


async def test_reloads_after_a_crash_of_the_tab(
    tab: MainTab, devtools: FakeDevTools
) -> None:
    crashed = devtools.handlers["Target.targetCrashed"]
    await crashed({"targetId": "other", "status": "crashed", "errorCode": 5})
    assert devtools.commands == []
    await crashed({"targetId": "main", "status": "crashed", "errorCode": 5})
    assert devtools.commands == [("Page.reload", {})]


async def test_opens_a_new_window_in_the_main_tab(
    tab: MainTab, devtools: FakeDevTools
) -> None:
    async def change(target_id: str, target_type: str, url: str) -> None:
        target = {"targetId": target_id, "type": target_type, "url": url}
        await devtools.handlers["Target.targetInfoChanged"]({"targetInfo": target})

    await change("main", "page", "http://localhost/other")
    tab._on_url.assert_called_once_with("http://localhost/other")
    await change("worker", "service_worker", "http://localhost/worker.js")
    await change("new", "page", "")
    await change("new", "page", "about:blank")
    assert devtools.commands == []

    await change("new", "page", "http://localhost/new")
    await change("new", "page", "http://localhost/new")
    assert devtools.commands == [
        ("Target.closeTarget", {"targetId": "new"}),
        ("Page.navigate", {"url": "http://localhost/new"}),
    ]
