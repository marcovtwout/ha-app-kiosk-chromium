"""Start and stop of the kiosk."""

import asyncio
import logging
import signal
import sys

from .chromium import launch
from .commands import handle_command
from .context import Context, KioskError
from .devices.display import Display
from .devices.keyboard import Keyboard
from .mqtt.client import MqttClient, load_broker
from .mqtt.discovery import state_url
from .options import from_environment

log = logging.getLogger(__name__)


async def run() -> None:
    """Run the kiosk until the app is stopped.

    The order matters in two places:
    - The keyboard is followed before Chromium starts, because it may appear right after that.
    - MQTT is last, because the entities become available then: the kiosk has to work.

    When one task fails, the task group cancels the others and passes on the error.
    """
    # When the app stops, cancel this task
    cancel = asyncio.current_task().cancel
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, cancel)

    # Options and MQTT login, from run.sh
    options = from_environment()
    broker = load_broker()
    mqtt = MqttClient(broker) if broker else None
    publish = mqtt.publish if mqtt else lambda _name, _value: None

    # Display, with a new keyboard every time that its output is enabled
    keyboard = Keyboard(publish)
    display = Display(options, publish, on_enabled=keyboard.restart)
    await display.configure()
    await display.turn_on()

    # Home Assistant
    await launch.wait_for_url(options.start_url)

    async with asyncio.TaskGroup() as tasks:
        tasks.create_task(keyboard.watch())
        tab = await launch.start(
            options.start_url, tasks, on_url=lambda url: publish("url", state_url(url))
        )
        tasks.create_task(display.watch())
        tasks.create_task(display.wake_on_touch())
        log.info("Kiosk started")

        if mqtt:
            ctx = Context(options, display, keyboard, tab)
            mqtt.start(
                lambda name, value: tasks.create_task(handle_command(ctx, name, value))
            )
        else:
            log.info("No entities: install an MQTT broker and restart this app")


def main() -> int:
    """Run the kiosk and return the exit code: 0 after a normal stop, 1 after an error.

    "except*" also looks inside the error of a task group, which can hold several errors.
    """
    logging.basicConfig(  # same format as bashio in run.sh
        level=logging.INFO,
        format="[%(asctime)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    exit_code = 1
    try:
        asyncio.run(run())
    except* asyncio.CancelledError:
        log.info("Stopping")
        exit_code = 0
    except* KioskError as group:
        for err in group.exceptions:
            log.error("%s", err)
    except* Exception:
        log.exception("Unexpected error")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
