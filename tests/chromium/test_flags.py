"""Tests for the flags of Chromium."""

from kiosk.chromium.flags import build_flags

URL = "http://localhost/dashboard?kiosk=1"


def test_opens_url_in_a_maximized_app_window() -> None:
    flags = build_flags(URL)
    assert f"--app={URL}" in flags
    assert "--start-maximized" in flags
    assert "--kiosk" not in flags


def test_flags_are_unique_and_keep_the_sandbox() -> None:
    flags = build_flags(URL)
    names = [flag.split("=")[0] for flag in flags]
    assert len(names) == len(set(names))
    assert not any("sandbox" in name for name in names)


def test_keeps_the_profile_but_not_the_cache() -> None:
    flags = build_flags(URL)
    assert "--user-data-dir=/data/chromium" in flags
    assert "--disk-cache-dir=/tmp/chromium-cache" in flags
