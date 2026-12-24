"""Tests for the MQTT client, with a fake paho client."""

import asyncio
import json
import os
from unittest.mock import Mock, call

import pytest

from kiosk.mqtt import client as client_module
from kiosk.mqtt.client import Broker, MqttClient, load_broker
from kiosk.mqtt.discovery import discovery_payload

BROKER = Broker("core-mosquitto", 1883, "app", "secret")


def test_load_broker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KIOSK_MQTT_HOST", "core-mosquitto")
    monkeypatch.setenv("KIOSK_MQTT_PORT", "1883")
    monkeypatch.setenv("KIOSK_MQTT_USERNAME", "app")
    monkeypatch.setenv("KIOSK_MQTT_PASSWORD", "secret")
    broker = load_broker()
    assert broker == BROKER
    assert "secret" not in repr(broker)
    assert not [name for name in os.environ if name.startswith("KIOSK_MQTT")]


def test_load_broker_without_a_broker() -> None:
    assert load_broker() is None


@pytest.fixture
def paho(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """The fake paho client."""
    fake = Mock()
    monkeypatch.setattr(client_module.paho, "Client", Mock(return_value=fake))
    return fake


async def connect(paho: Mock, code: int = 0) -> None:
    paho.on_connect(paho, None, {}, code)
    await asyncio.sleep(0)


async def test_connects_in_the_background(paho: Mock) -> None:
    MqttClient(BROKER).start(Mock())
    paho.username_pw_set.assert_called_once_with("app", "secret")
    paho.will_set.assert_called_once_with(
        "kiosk_chromium/availability", "offline", retain=True
    )
    paho.connect_async.assert_called_once_with("core-mosquitto", 1883)
    paho.publish.assert_not_called()
    await connect(paho)
    assert (
        call("kiosk_chromium/availability", "online", retain=True)
        in paho.publish.mock_calls
    )


async def test_logs_a_problem_once(
    paho: Mock, caplog: pytest.LogCaptureFixture
) -> None:
    MqttClient(BROKER).start(Mock())
    with caplog.at_level("INFO"):
        await connect(paho, code=5)
        paho.on_disconnect(paho, None, 5)
        paho.on_connect_fail(paho, None)
        await connect(paho)
        paho.on_disconnect(paho, None, 7)
        await asyncio.sleep(0)
    assert len(caplog.messages) == 3
    assert "not authorised" in caplog.messages[0]
    assert caplog.messages[1] == "Connected to the MQTT broker"
    assert "No connection" in caplog.messages[2]


async def test_publishes_new_states_and_all_after_a_reconnect(paho: Mock) -> None:
    def sent() -> list[tuple[str, str]]:
        states = [c.args for c in paho.publish.mock_calls if "/state" in c.args[0]]
        paho.publish.reset_mock()
        return states

    client = MqttClient(BROKER)
    client.start(Mock())
    client.publish("display", "ON")
    assert sent() == []

    await connect(paho)
    messages = {c.args[0]: c.args[1] for c in paho.publish.mock_calls}
    discovery = messages["homeassistant/device/kiosk_chromium/config"]
    assert json.loads(discovery) == discovery_payload()
    assert all(c.kwargs == {"retain": True} for c in paho.publish.mock_calls)
    assert sent() == [("kiosk_chromium/display/state", "ON")]

    client.publish("display", "ON")
    assert sent() == []
    client.publish("display", "OFF")
    assert sent() == [("kiosk_chromium/display/state", "OFF")]

    paho.on_disconnect(paho, None, 7)
    await connect(paho)
    assert sent() == [("kiosk_chromium/display/state", "OFF")]


async def test_passes_commands_on_but_not_old_ones(paho: Mock) -> None:
    on_command = Mock()
    MqttClient(BROKER).start(on_command)
    await connect(paho)
    paho.subscribe.assert_called_once_with("kiosk_chromium/+/set")
    for retain in (True, False):
        message = Mock(
            topic="kiosk_chromium/display/set", payload=b"OFF", retain=retain
        )
        paho.on_message(paho, None, message)
    await asyncio.sleep(0)
    on_command.assert_called_once_with("display", "OFF")
