<?xml version="1.0"?>
<!--
  Settings of labwc. Only what a feature needs; everything else is the labwc default.
  run.sh turns this template into rc.xml and fills in the name of the display.
-->
<labwc_config>
  <!-- Some monitors disconnect and reconnect in standby. labwc would then turn the display back on.
       With "no", labwc never turns it on by itself, also not at startup: display.py does that. -->
  <core><autoEnableOutputs>no</autoEnableOutputs></core>
  <!-- Touch follows the display, also when rotated. No mouse emulation: Chromium gets real touch events. -->
  <touch mapToOutput="@DISPLAY@" mouseEmulation="no" />
  <!-- No title bar on the maximized app window, see window_flags() in chromium/flags.py. -->
  <theme><maximizedDecoration>none</maximizedDecoration></theme>
  <!-- Hide the pointer as soon as a window opens. A mouse movement shows it again. -->
  <windowRules>
    <windowRule identifier="*"><action name="HideCursor" /></windowRule>
  </windowRules>
</labwc_config>
