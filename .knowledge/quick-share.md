# Quick Share (Android Nearby Share) — Packet

_Last verified: 2026-12-10._

## Setup

- Client: **Packet** (`packet` from archlinuxcn/AUR, GTK4/libadwaita, app id
  `io.github.nozwock.Packet`), built on the rquickshare core (`rqs_lib`).
- Settings are stored in dconf at `/io/github/nozwock/Packet/`. Device name `t490`,
  downloads go to `~/Downloads`. `run-in-background=false` and `auto-start=false`, so
  **Packet only receives while its window is open**. Closing the window stops the RQS
  service and unregisters mDNS.
- Port: random unless `enable-static-port` is set (9300 when static).
- Logs go to the user journal (`journalctl --user | grep -E 'rqs_lib|packet::'`).

## Requirements

- Bluetooth powered on. Packet listens for the phone's BLE "sharing nearby" beacon and
  re-announces itself over mDNS. `/etc/bluetooth/main.conf` has `AutoEnable=false`, so
  Bluetooth is off after boot. Turn it on with `bluetoothctl power on`.
- Same Wi-Fi LAN with working mDNS. avahi-daemon runs. Packet announces the service
  `_FC9F5ED42C8A._tcp` on all interfaces, including docker0 and tailscale0. On wlan0
  it carries only the LAN address, so the extra interfaces are harmless.
- Firewall: no filtering is active (`/etc/nftables.conf` exists but `nftables.service`
  is disabled and its ruleset is not loaded).

## Pixel 9 behaviour

- **Laptop → phone works** (verified 2026-12-10). The phone must have Quick Share
  visibility set to *Everyone*, because Packet cannot sign in to the Google account.
- **Phone → laptop: `t490` does not appear** (2026-12-10). A capture showed the phone's
  BLE beacon reaching Packet and Packet replying over mDNS, but the phone sent no Wi-Fi
  traffic while the Quick Share send screen was open. This matches
  nozwock/packet#140 and #122: newer Quick Share versions drop the router Wi-Fi when
  the send screen opens (linked to the AirDrop / "Share with Apple devices" interop,
  which uses Wi-Fi Direct).
- **Working workaround (verified 2026-12-10):** in the phone's Quick Share send screen
  tap *Use QR code*, then *Cancel*. `t490` then appears for a while, and the transfer
  to the laptop succeeds.
- Other community workarounds (not tested here): turn off *Share with Apple devices*
  in the phone's Quick Share settings (this also disables AirDrop interop), or start
  the share from inside an app (Files, Photos) instead of the system share panel.
