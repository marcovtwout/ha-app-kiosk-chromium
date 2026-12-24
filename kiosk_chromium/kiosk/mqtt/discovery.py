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
            "url": {
                "platform": "text",
                "name": "URL",
                "unique_id": f"{TOPIC}_url",
                "state_topic": f"{TOPIC}/url/state",
                "command_topic": f"{TOPIC}/url/set",
            },
            "home": {
                "platform": "button",
                "name": "Home",
                "unique_id": f"{TOPIC}_home",
                "command_topic": f"{TOPIC}/home/set",
            },
            "reload": {
                "platform": "button",
                "name": "Reload",
                "unique_id": f"{TOPIC}_reload",
                "command_topic": f"{TOPIC}/reload/set",
            },
            "keyboard": {
                "platform": "switch",
                "name": "Keyboard",
                "unique_id": f"{TOPIC}_keyboard",
                "state_topic": f"{TOPIC}/keyboard/state",
                "command_topic": f"{TOPIC}/keyboard/set",
            },
        },
    }


def state_url(url: str) -> str:
    """Shorten a URL for Home Assistant, which allows 255 characters.

    The part after ? or # may contain a login code, so leave it out.
    """
    return url.split("?")[0].split("#")[0][:255]
