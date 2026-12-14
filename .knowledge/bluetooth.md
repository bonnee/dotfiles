# Bluetooth

_Last verified: 2026-12-14._

## Device battery levels

- BlueZ (5.88) exposes battery as `org.bluez.Battery1` only from its own sources:
  GATT Battery Service (BLE), HFP headset commands, or a registered battery provider
  (`org.bluez.BatteryProviderManager1`, available without `--experimental`).
  `bluetoothctl info`, the Waybar `bluetooth` module (`{device_battery_percentage}`)
  and Overskride all read `Battery1`. BLE controllers such as the Stadia controller
  report this way.
- Classic-BT HID devices (game controllers) report battery, if at all, through a
  kernel HID driver as a `power_supply` with `scope=Device`
  (`/sys/class/power_supply/`). UPower sees those; BlueZ does not, so they do not
  appear in `bluetoothctl` or the Waybar `bluetooth` module.
- Waybar (`~/.config/waybar/t490`) shows them with `upower#gamepad-ps` (model
  `Wireless Controller`) and `upower#gamepad-switch` (model `Pro Controller`),
  matched by UPower model because the `power_supply` name changes per mode and,
  for hid-nintendo, per connection. `hide-if-empty` hides each while its device
  is absent. The upower module's label is ellipsizable: with a long window title
  (`sway/window` `max-length` 192) it collapses to "…", so `style.css` sets
  `#upower label { min-width: 64px; }`. Decision: no bridge service into BlueZ (owner prefers no extra
  running service).

## GameSir Nova Lite controller

The controller's connection mode (chosen at power-on) sets its identity, BT address
(only the fourth byte differs between modes) and kernel driver; each mode is a
separate pairing. List them with `bluetoothctl devices`.

| Mode | Shows as | Driver | Battery |
|---|---|---|---|
| Default | GameSir-Nova Lite `3537:1041` | hid-generic | none (no battery usage in the HID descriptor) |
| PS4 | Wireless Controller `054c:09cc` | playstation | exact % |
| Switch | Pro Controller `057e:2009` | nintendo | 5 coarse levels (UPower maps High → 70 %) |

- In Switch mode hid-nintendo logs `joycon_enforce_subcmd_rate_strict: exceeded max
  attempts` during init; the controller still initialises (calibration, player LED).
