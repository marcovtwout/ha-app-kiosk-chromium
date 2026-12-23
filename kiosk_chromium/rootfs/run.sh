#!/usr/bin/with-contenv bashio
# Start script of the app. It runs once, every time the app starts.
#
# As root, it prepares everything:
#   export_options       read the options of the app
#   prepare_unix_user    create the directories of user "kiosk", and give it access to the graphics devices
#   start_seatd          give labwc access to the display and input devices without root
#
# As user "kiosk", it runs the kiosk:
#   start_session        run labwc, which starts the Python code in /opt/kiosk
#
# Python gets the options as environment variables: KIOSK_*.
# When the session ends by itself, something went wrong. The script then exits with an error too.

# ---------- Functions ----------

# Make the app options available as environment variables. The Supervisor has
# already checked them against the schema in config.yaml.
export_options() {
    KIOSK_START_URL=$(bashio::config 'start_url')
    KIOSK_DISPLAY_ROTATION=$(bashio::config 'display_rotation')
    KIOSK_DISPLAY_SCALE=$(bashio::config 'display_scale')
    KIOSK_DISPLAY_DEVICE=""
    if bashio::config.has_value 'display_device'; then
        KIOSK_DISPLAY_DEVICE=$(bashio::config 'display_device')
    fi
    export KIOSK_START_URL KIOSK_DISPLAY_ROTATION KIOSK_DISPLAY_SCALE KIOSK_DISPLAY_DEVICE

    bashio::log.info "Options: start_url=${KIOSK_START_URL} display_rotation=${KIOSK_DISPLAY_ROTATION}" \
        "display_scale=${KIOSK_DISPLAY_SCALE} display_device=${KIOSK_DISPLAY_DEVICE:-(first connected)}"
}

# Create the directories of user "kiosk" and give it access to the graphics devices.
prepare_unix_user() {
    local gid gids group

    export HOME=/tmp/kiosk XDG_RUNTIME_DIR=/tmp/runtime
    install -d -o kiosk -g kiosk -m 700 "${HOME}" "${XDG_RUNTIME_DIR}"

    # labwc and Chromium open these devices themselves. The group ids come from the host.
    gids=$(stat -c %g /dev/dri/card* /dev/dri/renderD* | sort -u)
    for gid in ${gids}; do
        group=$(getent group "${gid}" | cut -d: -f1 || true)
        if [[ -z "${group}" ]]; then
            group="dri${gid}"
            addgroup -g "${gid}" "${group}"
        fi
        addgroup kiosk "${group}"
    done
}

# Start seatd. It gives labwc access to the display and input devices without root.
start_seatd() {
    # Not bound to a virtual terminal, because the container has none.
    SEATD_VTBOUND=0 seatd -g kiosk &
    # Wait until it accepts connections.
    timeout 5 sh -c 'until [ -S /run/seatd.sock ]; do sleep 0.1; done' \
        || bashio::exit.nok "seatd did not start"
    export LIBSEAT_BACKEND=seatd
}

# Run labwc, with the Python code as its session: when Python stops, labwc stops too.
start_session() {
    su-exec kiosk dbus-run-session -- labwc -S "python3 -m kiosk" || true
}

# ---------- Start ----------

bashio::log.info "Starting Kiosk Chromium"

export_options
prepare_unix_user
start_seatd
start_session

bashio::exit.nok "The kiosk stopped unexpectedly"  # a normal stop never gets here
