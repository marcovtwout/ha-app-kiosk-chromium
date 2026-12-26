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
3. Log in on the touchscreen.
4. Turn on **Start on boot** when everything works.

You stay logged in after a restart.

### Touch

These gestures work on the touchscreen:

- Swipe right to go back to the previous page.
- Touch a text field to show the on-screen keyboard.
- Touch the screen to wake the display.

### Settings in Home Assistant

You choose these settings in the
[profile](https://www.home-assistant.io/docs/configuration/user-configuration/#about-your-account-profile)
of the user that is logged in on the kiosk:

- Theme: the automatic theme is dark on the kiosk
- Default dashboard: the first page of the kiosk, unless the option `start_url` opens another one
- Always hide the sidebar: under "This browser", so it only applies to the kiosk
- Language: also applies to dates and numbers

The other settings apply to every device of that user. Create a separate user for the kiosk if you want
other settings there than on your phone or computer.

## Configuration

The **Configuration** tab explains which values you can use.

| Option             | What it does                                                                           |
| ------------------ | -------------------------------------------------------------------------------------- |
| `start_url`        | Sets the page to open at start, where `localhost` is your Home Assistant device itself |
| `display_rotation` | Rotates the image, and touch with it                                                   |
| `display_scale`    | Makes everything on the screen larger or smaller                                       |
| `display_device`   | Selects a display when more than one is connected, by its name in the log of the app   |

Restart the app after a change.

## MQTT entities and automations

Set up [an MQTT broker and the MQTT integration](https://www.home-assistant.io/integrations/mqtt/#setting-up-a-broker)
before you start the app. Home Assistant then adds a device "Kiosk Chromium" with these entities:

| Entity                           | What it does                                                                       |
| -------------------------------- | ---------------------------------------------------------------------------------- |
| `switch.kiosk_chromium_display`  | Turns the display on or off                                                        |
| `text.kiosk_chromium_url`        | Shows the current page, and opens another one                                      |
| `button.kiosk_chromium_home`     | Opens the start URL                                                                |
| `button.kiosk_chromium_reload`   | Reloads the page                                                                   |
| `switch.kiosk_chromium_keyboard` | Shows or hides the on-screen keyboard, which also appears and disappears by itself |

Good to know:

- When you turn the display off, it stays off until Home Assistant turns it on or someone touches the
  screen.
- For the URL, you can use a full URL, or a path such as `/my-dashboard/cameras`.

### Automation examples

<details>
<summary>Turn the display off at night, and on in the morning</summary>

```yaml
- alias: Kiosk off at night
  triggers:
    - trigger: time
      at: "23:00:00"
  actions:
    - action: switch.turn_off
      target:
        entity_id: switch.kiosk_chromium_display
- alias: Kiosk on in the morning
  triggers:
    - trigger: time
      at: "07:00:00"
  actions:
    - action: switch.turn_on
      target:
        entity_id: switch.kiosk_chromium_display
```

</details>

<details>
<summary>Show the camera when someone rings the doorbell</summary>

```yaml
- alias: Kiosk shows the front door
  triggers:
    - trigger: state
      entity_id: binary_sensor.doorbell
      to: "on"
  actions:
    - action: switch.turn_on
      target:
        entity_id: switch.kiosk_chromium_display
    - action: text.set_value
      target:
        entity_id: text.kiosk_chromium_url
      data:
        value: /my-dashboard/front-door
```

</details>

## Known issues and limitations

- When you are stuck on a page, swipe right to go back. If that does not help, restart the app or press
  the Home button from the MQTT integration.
- Connect a mouse, keyboard or touchscreen before you start the app. Home Assistant only gives access to
  devices that are there at the start.
- Functions of Chromium that make no sense on a kiosk are turned off, such as printing, downloading and
  uploading files. See
  [`kiosk.json`](https://github.com/marcovtwout/ha-app-kiosk-chromium/blob/main/kiosk_chromium/rootfs/etc/chromium/policies/managed/kiosk.json)
  and [`flags.py`](https://github.com/marcovtwout/ha-app-kiosk-chromium/blob/main/kiosk_chromium/kiosk/chromium/flags.py)
  for the full list.
- Chromium functions that contact Google are disabled. This also turns off Safe Browsing and the updates
  of the list of revoked certificates, so only open sites that you trust.
- On a Raspberry Pi 5, the app uses about 500 MB of memory and 1% of the processor on average. A live
  H.264 camera adds about 200 MB and 10%. Home Assistant itself already needs 2 GB.

## Support

When something goes wrong, check the log of the app first. For a bug or a question,
[open an issue on GitHub](https://github.com/marcovtwout/ha-app-kiosk-chromium/issues) and add the log.

## Development

See [DEVELOPMENT.md](https://github.com/marcovtwout/ha-app-kiosk-chromium/blob/main/DEVELOPMENT.md)
for how the app works, and why it needs its permissions.

## License

[MIT License](https://github.com/marcovtwout/ha-app-kiosk-chromium/blob/main/LICENSE)
