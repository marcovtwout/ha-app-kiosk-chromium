"""Configuration of Chromium: its flags, and the directory of the profile."""

from pathlib import Path

# /data is the only directory that survives a restart of the app.
PROFILE = Path("/data/chromium")


def window_flags(url: str) -> list[str]:
    """Return the flags for the window: maximized, without tabs and address bar.

    Not --kiosk, because labwc draws a fullscreen window on top of the on-screen keyboard.
    """
    return [f"--app={url}", "--start-maximized"]


def build_flags(url: str) -> list[str]:
    """Return all flags for Chromium.

    Settings that Chromium has an official policy for are in
    rootfs/etc/chromium/policies/managed/kiosk.json: questions and bars that make no sense
    on a kiosk, sound without a touch, and no contact with Google.
    https://chromeenterprise.google/policies/
    """
    return [
        *window_flags(url),
        "--ozone-platform=wayland",
        # Stay logged in after a restart, but start with an empty cache.
        f"--user-data-dir={PROFILE}",
        "--disk-cache-dir=/tmp/chromium-cache",
        # Control over a pipe, see devtools.py.
        "--remote-debugging-pipe",
        # No windows and bars that make no sense on a kiosk.
        "--no-first-run",
        "--noerrdialogs",
        "--hide-crash-restore-bubble",
        # Dark, for pages that follow the system. Home Assistant does with its automatic theme.
        "--force-dark-mode",
        # Touchscreen: no scrollbars, and no zooming by accident.
        "--hide-scrollbars",
        "--disable-pinch",
        # A container has little shared memory.
        "--disable-dev-shm-usage",
        # No contact with Google: no updates of parts of Chromium, and no check for an account.
        "--disable-component-update",
        "--enable-features=SkipListAccountsWithoutGaiaCookies",
    ]
