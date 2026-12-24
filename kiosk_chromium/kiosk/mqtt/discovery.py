"""Configuration of MQTT: the topics, and the entities in Home Assistant."""

from typing import Any

TOPIC = "kiosk_chromium"
AVAILABILITY_TOPIC = f"{TOPIC}/availability"
DISCOVERY_TOPIC = f"homeassistant/device/{TOPIC}/config"


def discovery_payload() -> dict[str, Any]:
    """Describe the device and its entities. Home Assistant creates them from this message.

    https://www.home-assistant.io/integrations/mqtt/#mqtt-discovery
    """
    return {
        "device": {"identifiers": [TOPIC], "name": "Kiosk Chromium"},
        "origin": {"name": "Kiosk Chromium"},
        "availability_topic": AVAILABILITY_TOPIC,
        "components": {
            "display": {
                "platform": "switch",
                "name": "Display",
                "unique_id": f"{TOPIC}_display",
                "state_topic": f"{TOPIC}/display/state",
                "command_topic": f"{TOPIC}/display/set",
            },
        },
    }
