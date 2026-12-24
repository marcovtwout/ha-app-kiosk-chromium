"""Tests for the app options."""

import pytest

from kiosk.context import KioskError
from kiosk.options import Options, from_environment, resolve_url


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


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("", "http://ha.test:8123/start/0?kiosk=1"),
        ("/lovelace/cameras", "http://ha.test:8123/lovelace/cameras"),
        ("https://example.com/page", "https://example.com/page"),
    ],
)
def test_resolve_url(value: str, expected: str) -> None:
    assert resolve_url("http://ha.test:8123/start/0?kiosk=1", value) == expected


@pytest.mark.parametrize(
    "value",
    ["file:///etc/passwd", "chrome://settings", "javascript:alert(1)", " JavaScript:x"],
)
def test_resolve_url_refuses_other_urls(value: str) -> None:
    with pytest.raises(KioskError, match="Only http and https"):
        resolve_url("http://ha.test/", value)
