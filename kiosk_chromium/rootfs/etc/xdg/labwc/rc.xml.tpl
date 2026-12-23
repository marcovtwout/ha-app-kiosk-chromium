<?xml version="1.0"?>
<!--
  Settings of labwc. Only what a feature needs; everything else is the labwc default.
  run.sh turns this template into rc.xml and fills in the name of the display.
-->
<labwc_config>
  <!-- Touch follows the display, also when rotated. No mouse emulation: Chromium gets real touch events. -->
  <touch mapToOutput="@DISPLAY@" mouseEmulation="no" />
  <!-- Hide the pointer as soon as a window opens. A mouse movement shows it again. -->
  <windowRules>
    <windowRule identifier="*"><action name="HideCursor" /></windowRule>
  </windowRules>
</labwc_config>
