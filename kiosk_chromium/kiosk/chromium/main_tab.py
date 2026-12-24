"""The main tab of Chromium: open and reload pages.

The DevTools protocol calls a tab or window a "target" of the type "page".
"""

import asyncio

from .devtools import DevTools, DevToolsError


class MainTab:
    """The tab that the kiosk shows."""

    def __init__(self, devtools: DevTools) -> None:
        self._devtools = devtools
        self._target_id = ""
        self._session = ""

    async def attach(self) -> None:
        """Connect to the tab that Chromium opened at the start."""
        self._target_id = await self._find_tab()
        result = await self._devtools.send(
            "Target.attachToTarget", {"targetId": self._target_id, "flatten": True}
        )
        self._session = result["sessionId"]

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
