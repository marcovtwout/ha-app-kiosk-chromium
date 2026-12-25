# Home Assistant App: Kiosk Chromium

Run the Chromium browser on the Home Assistant device you already use, and show your dashboards on a
touchscreen connected to it.

See the [README on GitHub](https://github.com/marcovtwout/ha-app-kiosk-chromium#requirements) for the
requirements and the installation.

## How to use

After the installation, you set up the kiosk once:

1. Check the start URL on the **Configuration** tab. See [Configuration](#configuration).
2. Connect the monitor and the touchscreen, and start the app. Stop other kiosk apps first: only one
   app can use the display.
3. Log in on the touchscreen. The keyboard appears when you touch a text field.
4. Turn on **Start on boot** when everything works.

You stay logged in after a restart. Swipe right to go back to the previous page.

## Configuration

The **Configuration** tab explains which values you can use.

| Option             | What it does                                                                           |
| ------------------ | -------------------------------------------------------------------------------------- |
| `start_url`        | Sets the page to open at start, where `localhost` is your Home Assistant device itself |
| `display_rotation` | Rotates the image, and touch with it                                                   |
| `display_scale`    | Makes everything on the screen larger or smaller                                       |
| `display_device`   | Selects a display when more than one is connected, by its name in the log of the app   |

Restart the app after a change.

## Known issues and limitations

- Connect a mouse, keyboard or touchscreen before you start the app. Home Assistant only gives access to
  devices that are there at the start.
- Functions of Chromium that make no sense on a kiosk are turned off, such as printing, downloading and
  uploading files. See
  [`kiosk.json`](https://github.com/marcovtwout/ha-app-kiosk-chromium/blob/main/kiosk_chromium/rootfs/etc/chromium/policies/managed/kiosk.json)
  and [`flags.py`](https://github.com/marcovtwout/ha-app-kiosk-chromium/blob/main/kiosk_chromium/kiosk/chromium/flags.py)
  for the full list.

## Support

When something goes wrong, check the log of the app first. For a bug or a question,
[open an issue on GitHub](https://github.com/marcovtwout/ha-app-kiosk-chromium/issues) and add the log.

## License

[Apache License 2.0](https://github.com/marcovtwout/ha-app-kiosk-chromium/blob/main/LICENSE)
