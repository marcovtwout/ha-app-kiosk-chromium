"""Tests for the entities in Home Assistant."""

from kiosk.mqtt.discovery import discovery_payload


def test_discovery() -> None:
    payload = discovery_payload()
    assert payload["device"]["identifiers"]
    assert payload["origin"]["name"]
    components = payload["components"]
    ids = [component["unique_id"] for component in components.values()]
    assert len(ids) == len(set(ids))
    for name, component in components.items():
        assert component["platform"] == "switch"
        assert component["name"]
        assert component["command_topic"] == f"kiosk_chromium/{name}/set"
        assert component["state_topic"] == f"kiosk_chromium/{name}/state"
