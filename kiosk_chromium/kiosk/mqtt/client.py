"""Connect the kiosk to Home Assistant over MQTT.

paho-mqtt has its own thread. That thread only passes events on: all logic runs in the main thread.
https://www.home-assistant.io/integrations/mqtt/
"""

import asyncio
import json
import logging
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import paho.mqtt.client as paho

from .discovery import AVAILABILITY_TOPIC, DISCOVERY_TOPIC, TOPIC, discovery_payload

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Broker:
    """How to connect to the MQTT broker. The password is never shown."""

    host: str
    port: int
    username: str
    password: str = field(repr=False)


def load_broker() -> Broker | None:
    """Read the login of the broker from run.sh. Without a broker, there is none.

    Also removes it from the environment, because Chromium gets a copy of that.
    """
    host = os.environ.pop("KIOSK_MQTT_HOST", "")
    port = os.environ.pop("KIOSK_MQTT_PORT", "")
    username = os.environ.pop("KIOSK_MQTT_USERNAME", "")
    password = os.environ.pop("KIOSK_MQTT_PASSWORD", "")
    if not host:
        return None
    return Broker(host, int(port), username, password)


class MqttClient:
    """The connection with the MQTT broker. Keeps trying when the broker does not answer."""

    def __init__(self, broker: Broker) -> None:
        self._broker = broker
        self._connected = False
        self._problem_logged = False
        self._states: dict[str, str] = {}  # the last known state of each entity

        self._client = paho.Client()
        self._client.username_pw_set(broker.username, broker.password)
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)
        # The broker sends this for us when the connection is lost, also when the app stops.
        self._client.will_set(AVAILABILITY_TOPIC, "offline", retain=True)

    def start(self, on_command: Callable[[str, str], None]) -> None:
        """Connect in the background. A command has the name of the entity and a value.

        A command that the broker kept is ignored: it would run again at every start.
        """
        call = asyncio.get_running_loop().call_soon_threadsafe
        self._client.on_connect = lambda _client, _data, _flags, code: call(
            self._on_connect, code
        )
        self._client.on_connect_fail = lambda _client, _data: call(
            self._on_disconnect, "no answer"
        )
        self._client.on_disconnect = lambda _client, _data, code: call(
            self._on_disconnect, paho.error_string(code)
        )

        def on_message(_client: Any, _data: Any, message: paho.MQTTMessage) -> None:
            if not message.retain:
                name = message.topic.split("/")[1]
                call(on_command, name, message.payload.decode(errors="replace"))

        self._client.on_message = on_message

        self._client.connect_async(self._broker.host, self._broker.port)
        self._client.loop_start()

    def publish(self, name: str, value: str) -> None:
        """Send the state of an entity when it is new."""
        if self._states.get(name) == value:
            return
        self._states[name] = value
        if self._connected:
            self._send_state(name)

    def _send_state(self, name: str) -> None:
        topic = f"{TOPIC}/{name}/state"
        self._client.publish(topic, self._states[name], retain=True)

    def _on_connect(self, code: int) -> None:
        """Send everything again, because the broker may have lost it after a restart."""
        if code != 0:
            self._on_disconnect(paho.connack_string(code))
            return

        log.info("Connected to the MQTT broker")
        self._connected = True
        self._problem_logged = False

        self._client.subscribe(f"{TOPIC}/+/set")
        self._client.publish(
            DISCOVERY_TOPIC, json.dumps(discovery_payload()), retain=True
        )
        self._client.publish(AVAILABILITY_TOPIC, "online", retain=True)
        for name in self._states:
            self._send_state(name)

    def _on_disconnect(self, reason: str) -> None:
        """Log the problem once, and not at every new attempt."""
        self._connected = False
        if not self._problem_logged:
            log.warning("No connection with the MQTT broker (%s), trying again", reason)
        self._problem_logged = True
