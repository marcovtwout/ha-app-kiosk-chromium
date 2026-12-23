#!/usr/bin/with-contenv bashio
# Start script of the app. It runs once, every time the app starts.
#
# As root, it prepares everything:
#   export_options       read the options of the app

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

# ---------- Start ----------

bashio::log.info "Starting Kiosk Chromium"

export_options
