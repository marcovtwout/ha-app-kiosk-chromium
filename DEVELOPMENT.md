# Development

How to check and build the app, and how it works. See the [README](./README.md) for the installation, and
[DOCS.md](./kiosk_chromium/DOCS.md) for the use.

## Design choices

- **Follow Home Assistant:** Home Assistant OS on a Raspberry Pi, a common touchscreen, and the current best
  practices for apps.
- **Quality dependencies:** use existing components that are proven and of good quality.
- **Build little:** connect these components, and only write code where it is really needed.
- **Stay close to the defaults:** keep the app generic, without personal preferences.
- **Few options:** only what a kiosk needs. The theme, for example, is a setting of Home Assistant.
- **MQTT control:** Home Assistant creates the entities from messages of the app. That needs no integration.
- **No hardcoded password:** the user logs in on the touchscreen. The app only keeps the profile of Chromium.
- **Policies before flags:** Chromium documents its policies
  ([`kiosk.json`](./kiosk_chromium/rootfs/etc/chromium/policies/managed/kiosk.json)), but its flags
  ([`flags.py`](./kiosk_chromium/kiosk/chromium/flags.py)) can disappear without notice.

## Checks and build

You need [uv](https://docs.astral.sh/uv/) and Docker. Run these commands in the root of the repository:

```sh
uv venv --python 3.14 && uv pip install --group dev
.venv/bin/ruff check && .venv/bin/ruff format --check && .venv/bin/pytest
docker build kiosk_chromium
```

See the [Home Assistant documentation](https://contributors.home-assistant.io/apps/) for apps in general.

## Chromium updates

Chromium and the other packages come from Alpine Linux. See the
[list of packages](https://pkgs.alpinelinux.org/packages?name=chromium&branch=v3.24&arch=aarch64) for its
current version of Chromium.

1. Raise `version` in [`config.yaml`](./kiosk_chromium/config.yaml) and describe it in
   [`CHANGELOG.md`](./kiosk_chromium/CHANGELOG.md). The build of a new version always installs the newest packages.
2. Test the app on a device: the display, touch, the keyboard and a camera.

For a newer version of Alpine Linux, also change `BUILD_FROM` in the [`Dockerfile`](./kiosk_chromium/Dockerfile).
That also brings new versions of labwc and squeekboard.

## Architecture

### Tech stack

- [Chromium](https://www.chromium.org/): the browser
- [labwc](https://labwc.github.io/): Wayland compositor, for the display, touch and windows
- [squeekboard](https://gitlab.gnome.org/World/Phosh/squeekboard): the on-screen keyboard
- Python: starts and controls the other parts, and talks to Home Assistant over MQTT

### Start

1. [`run.sh`](./kiosk_chromium/rootfs/run.sh) prepares everything as root: it reads the options, waits for
   the display, and gives the user `kiosk` access to the hardware.
2. labwc runs as the user `kiosk`, and starts the Python code. When Python stops, labwc and the app stop too.
3. Python turns on the display, starts the keyboard, waits for Home Assistant and starts Chromium.
4. With an MQTT broker, Python adds the entities to Home Assistant.

### Python code

The code is in [`kiosk`](./kiosk_chromium/kiosk). `__main__` starts all parts in order and connects them to each other:

- `mqtt`: the entities in Home Assistant, and the connection with the broker
- `commands`: runs a command from Home Assistant
- `chromium`: starts the browser, and controls its tab with the DevTools protocol
- `devices`: one module for each device

A device publishes its own state. It keeps watching that state, because it can also change by itself.

The packages `mqtt`, `chromium` and `devices` do not know each other. The display and the keyboard do not either.

The name of an entity, such as `display`, has to be the same in three places: in `mqtt/discovery.py`, in
`commands.py`, and where its state is published.

### Permissions

The app asks Home Assistant for these permissions:

| Permission                       | Reason                                                                  |
| -------------------------------- | ----------------------------------------------------------------------- |
| Host network                     | To notice when input devices reconnect                                  |
| Graphics and input devices, udev | To use the display and the touchscreen                                  |
| Audio                            | To play sound, such as of cameras                                       |
| MQTT service                     | To get the login of the broker, so the user does not have to fill it in |

Chromium runs in its own sandbox and not as administrator (root). Python controls it over a pipe, so there
is no network port for that.
