# https://contributors.home-assistant.io/apps/guides/dockerfile/
ARG BUILD_FROM=ghcr.io/home-assistant/base:3.24
FROM ${BUILD_FROM}

# Every new version of the app installs the newest packages. Without this line, a build can reuse
# the packages of the previous version.
ARG BUILD_VERSION

# seatd                      access to the display and input devices without root
#
# Without version numbers: Alpine removes old versions, so a pinned one breaks the build later.
# hadolint ignore=DL3018
RUN apk add --no-cache \
      seatd \
 && adduser -D -H -h /tmp/kiosk -s /sbin/nologin kiosk

COPY rootfs /
CMD ["/run.sh"]
