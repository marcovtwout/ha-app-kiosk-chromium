#!/usr/bin/with-contenv bashio
# Start script of the app. It runs once, every time the app starts.
#
# As root, it prepares everything:
#   export_options       read the options of the app
#   select_display       wait until the display is connected
#   export_mqtt_broker   get the login of the MQTT broker, when there is one
#   prepare_unix_user    create the directories of user "kiosk", and give it access to the graphics devices
#   write_labwc_config   put the name of the display in the settings of labwc
#   start_seatd          give labwc access to the display and input devices without root
#
# As user "kiosk", it runs the kiosk:
#   start_session        run labwc, which starts the Python code in /opt/kiosk
#
# Python gets the options and the login of the broker as environment variables: KIOSK_*.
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

# Look for a connected display and set KIOSK_DISPLAY_DEVICE to its name.
# When the display is set in the options, only that one counts.
find_display() {
    local connector name

    for connector in /sys/class/drm/card*-*; do
        name=${connector##*/card?-} # /sys/class/drm/card1-HDMI-A-1 becomes HDMI-A-1
        if [[ -n "${KIOSK_DISPLAY_DEVICE}" && "${KIOSK_DISPLAY_DEVICE}" != "${name}" ]]; then
            continue
        fi
        if [[ "$(<"${connector}/status")" == "connected" ]]; then
            KIOSK_DISPLAY_DEVICE=${name}
            return 0
        fi
    done
    return 1
}

# Wait until the display is connected. Never fall back to another one than in the options.
select_display() {
    local connector
    local wait_seconds=300 # after a power failure, a monitor may need more time than this device
    local wanted=${KIOSK_DISPLAY_DEVICE:-any display}
    local end=$((SECONDS + wait_seconds))

    for connector in /sys/class/drm/card*-*; do
        bashio::log.info "Display ${connector##*/card?-} is $(<"${connector}/status")"
    done

    bashio::log.info "Waiting up to ${wait_seconds} seconds for ${wanted}"
    until find_display; do
        if ((SECONDS >= end)); then
            bashio::exit.nok "Not connected after ${wait_seconds} seconds: ${wanted}"
        fi
        sleep 2
    done
    bashio::log.info "Using display ${KIOSK_DISPLAY_DEVICE}"
}

# Make the login of the MQTT broker available, when there is one. Python removes it again
# from the environment before it starts Chromium.
export_mqtt_broker() {
    if ! bashio::services.available 'mqtt'; then
        return
    fi
    KIOSK_MQTT_HOST=$(bashio::services 'mqtt' 'host')
    KIOSK_MQTT_PORT=$(bashio::services 'mqtt' 'port')
    KIOSK_MQTT_USERNAME=$(bashio::services 'mqtt' 'username')
    KIOSK_MQTT_PASSWORD=$(bashio::services 'mqtt' 'password')
    export KIOSK_MQTT_HOST KIOSK_MQTT_PORT KIOSK_MQTT_USERNAME KIOSK_MQTT_PASSWORD
}

# Create the directories of user "kiosk" and give it access to the graphics devices.
prepare_unix_user() {
    local gid gids group

    export HOME=/tmp/kiosk XDG_RUNTIME_DIR=/tmp/runtime
    install -d -o kiosk -g kiosk -m 700 "${HOME}" "${XDG_RUNTIME_DIR}"

    # The browser profile. User "kiosk" may enter /data, but not list its files.
    chmod o+x /data
    install -d -o kiosk -g kiosk -m 700 /data/chromium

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

# Fill in the name of the display in the settings of labwc.
write_labwc_config() {
    sed "s/@DISPLAY@/${KIOSK_DISPLAY_DEVICE}/" /etc/xdg/labwc/rc.xml.tpl > /etc/xdg/labwc/rc.xml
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
select_display
export_mqtt_broker
prepare_unix_user
write_labwc_config
start_seatd
start_session

bashio::exit.nok "The kiosk stopped unexpectedly"  # a normal stop never gets here
