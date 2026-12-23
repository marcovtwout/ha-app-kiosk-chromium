"""Tests for the app options."""

import pytest

from kiosk.context import KioskError
from kiosk.options import Options, from_environment


@pytest.fixture(autouse=True)
def environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KIOSK_START_URL", "http://localhost/")
    monkeypatch.setenv("KIOSK_DISPLAY_DEVICE", "HDMI-A-1")
    monkeypatch.setenv("KIOSK_DISPLAY_ROTATION", "90")
    monkeypatch.setenv("KIOSK_DISPLAY_SCALE", "1.5")


def test_reads_all_options() -> None:
    assert from_environment() == Options(
        start_url="http://localhost/",
        display_device="HDMI-A-1",
        display_rotation="90",
        display_scale="1.5",
    )


@pytest.mark.parametrize(
    "url", ["file:///etc/passwd", "chrome://flags", "localhost", ""]
)
def test_refuses_other_urls(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KIOSK_START_URL", url)
    with pytest.raises(KioskError, match="must start with http"):
        from_environment()
