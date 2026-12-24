"""Tests for the display, with a fake /sys and without real programs."""

import asyncio
from pathlib import Path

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
        self.seconds = 0
        self.drops_out_after: list[int] = []
        self.works = True
        self.failures = 0
        self.set("Off", "disabled")

    def set(self, dpms: str, enabled: str) -> None:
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

    async def sleep(self, _delay: float) -> None:
        self.seconds += 1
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
    return Display(options)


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


async def test_turn_on_enables_the_output(fake: FakeDisplay, display: Display) -> None:
    await display.turn_on()
    assert fake.commands == [CONFIGURE]


async def test_turn_on_from_standby(fake: FakeDisplay, display: Display) -> None:
    fake.set("Off", "enabled")
    await display.turn_on()
    assert fake.commands == ["wlopm --on HDMI-A-1"]


async def test_turn_on_again_when_the_monitor_drops_out(
    fake: FakeDisplay, display: Display
) -> None:
    fake.drops_out_after = [2]
    await display.turn_on()
    assert fake.commands == [CONFIGURE, CONFIGURE]
    assert display.is_on()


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


async def test_turn_off(
    fake: FakeDisplay, display: Display, caplog: pytest.LogCaptureFixture
) -> None:
    fake.set("On", "enabled")
    with caplog.at_level("INFO"):
        await display.turn_off()
        await display.turn_off()
    assert fake.commands == ["wlopm --off HDMI-A-1"]
    assert caplog.messages == ["Display HDMI-A-1 is off"]


async def test_commands_wait_for_each_other(
    fake: FakeDisplay, display: Display
) -> None:
    fake.set("Off", "enabled")
    await asyncio.gather(display.turn_on(), display.turn_off())
    assert fake.commands == ["wlopm --on HDMI-A-1", "wlopm --off HDMI-A-1"]
    assert not display.is_on()
