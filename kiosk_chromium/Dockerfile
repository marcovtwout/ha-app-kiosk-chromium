# https://contributors.home-assistant.io/apps/guides/dockerfile/
ARG BUILD_FROM=ghcr.io/home-assistant/base:3.24
FROM ${BUILD_FROM}

# Every new version of the app installs the newest packages. Without this line, a build can reuse
# the packages of the previous version.
ARG BUILD_VERSION

# chromium                   the browser
# labwc, seatd               Wayland compositor, and its access to the hardware
# swayidle                   tells when someone touches the screen, to wake the display
# wlopm, wlr-randr           turn the display on and off; rotation and scale
# squeekboard                on-screen keyboard
# gsettings-desktop-schemas  settings that squeekboard needs: without them, it crashes on the globe key
# dconf                      stores these settings
# dbus                       connection between squeekboard and Python
# mesa-dri-gallium           graphics drivers
# font-noto                  font
# python3, py3-paho-mqtt     the code in /opt/kiosk, and its MQTT client
# su-exec                    starts the session as user "kiosk"
#
# Without version numbers: Alpine removes old versions, so a pinned one breaks the build later.
# hadolint ignore=DL3018
RUN apk add --no-cache \
      chromium \
      labwc seatd swayidle wlopm wlr-randr \
      squeekboard gsettings-desktop-schemas dconf dbus \
      mesa-dri-gallium font-noto \
      python3 py3-paho-mqtt \
      su-exec \
 && adduser -D -H -h /tmp/kiosk -s /sbin/nologin kiosk

COPY rootfs /
COPY kiosk /opt/kiosk
ENV PYTHONPATH=/opt PYTHONUNBUFFERED=1
CMD ["/run.sh"]
