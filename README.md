# Home Assistant App: Kiosk Chromium

Run the Chromium browser on the Home Assistant device you already use, and show your dashboards on a
touchscreen connected to it.

> <img width="576" height="342" alt="image" src="https://github.com/user-attachments/assets/068c0b38-e91a-4047-b64f-565b9166a702" />
>
> <sub>My setup: a Raspberry Pi 5 running Home Assistant, connected to a wall-mounted touchscreen (iiyama ProLite T2455MSC-B2)</sub>

## Features

- Full Chromium browser: dashboards, dialogs and camera streams work like on a computer
- On-screen keyboard that appears when you touch a text field
- Entities in Home Assistant for your automations: turn the display off at night, or show the camera when
  someone rings the doorbell

## Requirements

- Home Assistant OS on recommended hardware, such as a
  [Raspberry Pi 4 or 5](https://www.home-assistant.io/installation/raspberrypi). At least 3 GB of memory is
  recommended.
- Only 64-bit ARM devices (`aarch64`) for now. Support for `amd64`, such as an Intel NUC, is planned.
- A monitor on HDMI, and a touchscreen on USB. A mouse also works.
- Optional: an MQTT broker, such as the
  [Mosquitto app](https://github.com/home-assistant/apps/blob/master/mosquitto/DOCS.md). You need it for
  the entities in Home Assistant.

## Installation

1. Add this repository to Home Assistant with this button:

   [![Open your Home Assistant instance and show the dialog to add this repository.][add-badge]][add]

   Or go to **Settings** > **Apps** > **Install app**, select **Repositories** in the menu at the top right,
   and add `https://github.com/marcovtwout/ha-app-kiosk-chromium`.
2. Install **Kiosk Chromium**.
3. Set up the kiosk: see [How to use](./kiosk_chromium/DOCS.md#how-to-use).

See [DOCS.md](./kiosk_chromium/DOCS.md) for the options, the entities and examples of automations.

## Development

See [DEVELOPMENT.md](./DEVELOPMENT.md) for how to check and build the app, and how it works.

## Credits

- Author: Marco van 't Wout
- Inspiration: [TouchKio](https://github.com/leukipp/touchkio) and
  [HAOS-kiosk](https://github.com/puterboy/HAOS-kiosk)

## License

[MIT License](./LICENSE)

[add-badge]: https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg
[add]: https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fmarcovtwout%2Fha-app-kiosk-chromium
