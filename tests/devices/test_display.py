"""Tests for the display, with a fake /sys and without real programs."""

import asyncio
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest

from kiosk.context import KioskError
from kiosk.devices import display as display_module
from kiosk.devices.display import Display
from kiosk.options import Options

CONFIGURE = "wlr-randr --output HDMI-A-1 --on --transform 90 --scale 1.5"


class FakeDisplay:
    """A display in a fake /sys. Reacts to commands, and can drop out like some monitors do."""

    def __init__(self, path: Path) -> None:
        self.path = path / "card1-HDMI-A-1"
        self.path.mkdir()
        self.commands: list[str] = []
        self.publish = Mock()
        self.times_enabled = 0
        self.seconds = 0
        self.drops_out_after: list[int] = []
        self.works = True
        self.failures = 0
        self.events: dict[int, tuple[str, str, str]] = {}
        self.set("Off", "disabled")

    def set(self, dpms: str, enabled: str, status: str = "connected") -> None:
        (self.path / "status").write_text(f"{status}\n")
        (self.path / "dpms").write_text(f"{dpms}\n")
        (self.path / "enabled").write_text(f"{enabled}\n")

    async def run(self, *command: str) -> None:
        self.commands.append(" ".join(command))
        if self.failures:
            self.failures -= 1
            raise KioskError("wlr-randr failed with exit code 1")
        if command[:2] == ("wlopm", "--off"):
            self.set("Off", "enabled")
        elif self.works:
            self.set("On", "enabled")

    async def on_enabled(self) -> None:
        self.times_enabled += 1

    async def sleep(self, _delay: float) -> None:
        self.seconds += 1
        if self.seconds in self.events:
            self.set(*self.events[self.seconds])
        if self.seconds == 30:
            raise asyncio.CancelledError
        if self.seconds in self.drops_out_after:
            self.set("Off", "disabled")


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeDisplay:
    fake = FakeDisplay(tmp_path)
    monkeypatch.setattr(display_module, "SYSFS", tmp_path)
    monkeypatch.setattr(display_module, "run", fake.run)
    monkeypatch.setattr(display_module.asyncio, "sleep", fake.sleep)
    return fake


def make_display(fake: FakeDisplay, name: str = "HDMI-A-1") -> Display:
    options = Options(
        start_url="http://localhost/",
        display_device=name,
        display_rotation="90",
        display_scale="1.5",
    )
    return Display(options, fake.publish, on_enabled=fake.on_enabled)


@pytest.fixture
def display(fake: FakeDisplay) -> Display:
    return make_display(fake)


@pytest.mark.parametrize(
    ("dpms", "enabled", "expected"),
    [
        ("On", "enabled", True),
        ("Off", "enabled", False),
        ("Off", "disabled", False),
        ("On", "disabled", False),
    ],
)
def test_is_on(
    fake: FakeDisplay, display: Display, dpms: str, enabled: str, expected: bool
) -> None:
    fake.set(dpms, enabled)
    assert display.is_on() is expected


def test_is_on_with_unknown_display(fake: FakeDisplay) -> None:
    with pytest.raises(KioskError, match="DP-1"):
        make_display(fake, "DP-1").is_on()


async def test_configure(fake: FakeDisplay, display: Display) -> None:
    await display.configure()
    assert fake.commands == [CONFIGURE]
    assert fake.times_enabled == 1


async def test_turn_on_enables_the_output(fake: FakeDisplay, display: Display) -> None:
    await display.turn_on()
    assert fake.commands == [CONFIGURE]


async def test_turn_on_from_standby(fake: FakeDisplay, display: Display) -> None:
    fake.set("Off", "enabled")
    await display.turn_on()
    assert fake.commands == ["wlopm --on HDMI-A-1"]
    assert fake.times_enabled == 0


async def test_turn_on_again_when_the_monitor_drops_out(
    fake: FakeDisplay, display: Display
) -> None:
    fake.drops_out_after = [2]
    await display.turn_on()
    assert fake.commands == [CONFIGURE, CONFIGURE]
    assert fake.times_enabled == 2
    assert display.is_on()


async def test_turn_on_reports_at_once(fake: FakeDisplay, display: Display) -> None:
    """The switch in Home Assistant does not wait until the display is stable."""
    seconds = []
    fake.publish.side_effect = lambda *_state: seconds.append(fake.seconds)
    fake.drops_out_after = [1]
    await display.turn_on()
    fake.publish.assert_called_once_with("display", "ON")
    assert seconds == [0]


async def test_turn_on_again_when_a_command_fails(
    fake: FakeDisplay, display: Display
) -> None:
    fake.failures = 2
    await display.turn_on()
    assert fake.commands == [CONFIGURE] * 3
    assert display.is_on()


async def test_turn_on_gives_up(fake: FakeDisplay, display: Display) -> None:
    fake.works = False
    with pytest.raises(KioskError, match="did not turn on after 20 attempts"):
        await display.turn_on()
    assert len(fake.commands) == 20
    fake.publish.assert_called_once_with("display", "OFF")


async def test_turn_off(
    fake: FakeDisplay, display: Display, caplog: pytest.LogCaptureFixture
) -> None:
    fake.set("On", "enabled")
    with caplog.at_level("INFO"):
        await display.turn_off()
        await display.turn_off()
    assert fake.commands == ["wlopm --off HDMI-A-1"]
    assert caplog.messages == ["Display HDMI-A-1 is off"]
    fake.publish.assert_called_once_with("display", "OFF")


async def test_commands_wait_for_each_other(
    fake: FakeDisplay, display: Display
) -> None:
    fake.set("Off", "enabled")
    await asyncio.gather(display.turn_on(), display.turn_off())
    assert fake.commands == ["wlopm --on HDMI-A-1", "wlopm --off HDMI-A-1"]
    assert not display.is_on()


ON = ("On", "enabled", "connected")
UNPLUGGED = ("Off", "disabled", "disconnected")
BACK = ("Off", "disabled", "connected")


async def watch(display: Display) -> None:
    """Follow the display for 30 (fake) seconds."""
    with pytest.raises(asyncio.CancelledError):
        await display.watch()


async def test_watch_turns_on_when_the_monitor_returns(
    fake: FakeDisplay, display: Display, caplog: pytest.LogCaptureFixture
) -> None:
    fake.set(*ON)
    display._last_on = True
    fake.events = {5: UNPLUGGED, 15: BACK}
    with caplog.at_level("INFO"):
        await watch(display)
    assert fake.commands == [CONFIGURE]
    assert caplog.messages == ["Display HDMI-A-1 is off", "Display HDMI-A-1 is on"]


async def test_watch_ignores_a_short_disconnect(
    fake: FakeDisplay, display: Display, caplog: pytest.LogCaptureFixture
) -> None:
    fake.set(*ON)
    display._last_on = True
    fake.events = {5: UNPLUGGED, 7: ON}
    with caplog.at_level("INFO"):
        await watch(display)
    assert fake.commands == []
    assert caplog.messages == []


async def test_watch_reports_nothing_during_a_command(
    fake: FakeDisplay, display: Display
) -> None:
    fake.set(*ON)
    display._last_on = True
    fake.events = {5: UNPLUGGED}
    async with display._lock:
        await watch(display)
    fake.publish.assert_not_called()


async def test_watch_leaves_the_display_off(
    fake: FakeDisplay, display: Display
) -> None:
    fake.set(*ON)
    await display.turn_off()
    fake.commands.clear()
    fake.events = {5: UNPLUGGED, 7: BACK}
    await watch(display)
    assert fake.commands == []
    assert display._last_on is False


async def test_watch_continues_after_a_failure(
    fake: FakeDisplay, display: Display, caplog: pytest.LogCaptureFixture
) -> None:
    display._last_on = True
    fake.works = False
    await watch(display)
    assert "did not turn on after 20 attempts" in caplog.text


@pytest.fixture
def three_touches(monkeypatch: pytest.MonkeyPatch) -> None:
    """Replace swayidle by a program that reports three touches and stops."""
    real_start = asyncio.create_subprocess_exec

    def start_fake(*_command: str, **options: Any) -> Any:
        return real_start("printf", "input\\ninput\\ninput\\n", **options)

    monkeypatch.setattr(display_module.asyncio, "create_subprocess_exec", start_fake)


@pytest.mark.usefixtures("three_touches")
async def test_touch_wakes_only_when_the_display_is_off(
    display: Display,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    turn_on = AsyncMock()
    monkeypatch.setattr(display, "is_on", Mock(side_effect=[True, False, True]))
    monkeypatch.setattr(display, "turn_on", turn_on)
    await display.wake_on_touch()
    turn_on.assert_awaited_once()
    assert "swayidle has stopped" in caplog.text


@pytest.mark.usefixtures("three_touches")
async def test_touch_still_wakes_after_a_failure(
    display: Display,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    turn_on = AsyncMock(side_effect=[KioskError("No display"), None, None])
    monkeypatch.setattr(display, "is_on", Mock(return_value=False))
    monkeypatch.setattr(display, "turn_on", turn_on)
    await display.wake_on_touch()
    assert turn_on.await_count == 3
    assert "No display" in caplog.text
