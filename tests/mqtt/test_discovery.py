"""Tests for the entities in Home Assistant."""

import pytest

from kiosk.mqtt.discovery import discovery_payload, state_url


def test_discovery() -> None:
    payload = discovery_payload()
    assert payload["device"]["identifiers"]
    assert payload["origin"]["name"]
    components = payload["components"]
    ids = [component["unique_id"] for component in components.values()]
    assert len(ids) == len(set(ids))
    for name, component in components.items():
        assert component["platform"] in ("switch", "text", "button")
        assert component["name"]
        assert component["command_topic"] == f"kiosk_chromium/{name}/set"
        if component["platform"] != "button":
            assert component["state_topic"] == f"kiosk_chromium/{name}/state"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("http://ha.test/page?code=secret#part", "http://ha.test/page"),
        ("http://ha.test/page#part?x", "http://ha.test/page"),
        ("http://ha.test/" + "x" * 300, "http://ha.test/" + "x" * 240),
    ],
)
def test_state_url(url: str, expected: str) -> None:
    assert state_url(url) == expected
