"""The main tab of Chromium: open and reload pages, and follow what happens.

A kiosk has no way to close a window, so there is only one tab. When a page opens a new window,
that window is closed, and its page opens in the main tab.

The DevTools protocol calls a tab or window a "target" of the type "page".
"""

import asyncio
import logging
from collections.abc import Callable

from .devtools import DevTools, DevToolsError, Message

log = logging.getLogger(__name__)


class MainTab:
    """The tab that the kiosk shows."""

    def __init__(self, devtools: DevTools, on_url: Callable[[str], None]) -> None:
        self._devtools = devtools
        self._on_url = on_url
        self._target_id = ""
        self._session = ""
        self._closed: set[str] = set()  # new windows that are already closed again

    async def attach(self) -> None:
        """Connect to the tab that Chromium opened at the start, and follow what happens."""
        self._target_id = await self._find_tab()
        result = await self._devtools.send(
            "Target.attachToTarget", {"targetId": self._target_id, "flatten": True}
        )
        self._session = result["sessionId"]

        self._devtools.on("Target.targetCrashed", self._on_crashed)
        self._devtools.on("Target.targetCreated", self._on_target_changed)
        self._devtools.on("Target.targetInfoChanged", self._on_target_changed)
        await self._devtools.send("Target.setDiscoverTargets", {"discover": True})

    async def _find_tab(self) -> str:
        """Return the id of the first tab. It may not be there yet, right after the start."""
        for _ in range(50):
            result = await self._devtools.send("Target.getTargets")
            for target in result["targetInfos"]:
                if target["type"] == "page":
                    return target["targetId"]
            await asyncio.sleep(0.2)
        raise DevToolsError("Chromium did not open a tab")

    async def navigate(self, url: str) -> None:
        """Open a page."""
        result = await self._devtools.send("Page.navigate", {"url": url}, self._session)
        if "errorText" in result:
            raise DevToolsError(f"Page did not open: {result['errorText']}")

    async def reload(self) -> None:
        """Reload the current page."""
        await self._devtools.send("Page.reload", session=self._session)

    async def _on_crashed(self, event: Message) -> None:
        """Reload the page after a crash of the tab. Chromium itself still runs then."""
        if event["targetId"] == self._target_id:
            log.warning("The page crashed (%s), reloading", event["status"])
            await self.reload()

    async def _on_target_changed(self, event: Message) -> None:
        """Report a new URL. Open the page of a new window in the main tab."""
        target = event["targetInfo"]
        target_id = target["targetId"]
        if target_id == self._target_id:
            self._on_url(target["url"])
            return

        if target["type"] != "page":
            return
        if target["url"] in ("", "about:blank"):
            return  # the URL follows in the next event
        if target_id in self._closed:
            return

        self._closed.add(target_id)
        log.info("Opening a new window in the main tab")
        await self._devtools.send("Target.closeTarget", {"targetId": target_id})
        await self.navigate(target["url"])
