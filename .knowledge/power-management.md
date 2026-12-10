# Power management — t490

_Last verified: 2026-12-10._

## Overview

- Kernel supports S3 and hibernate: `/sys/power/state` = `freeze mem disk`;
  `/sys/power/mem_sleep` = `s2idle [deep]` (deep selected);
  `/sys/power/disk` = `[platform] shutdown reboot suspend test_resume`.
- Hibernation is configured and has been used successfully (Oct 19 and Oct 20
  2026): 32 GiB swap on `/dev/nvme0n1p3`, with
  `resume=UUID=7054f9a5-d64a-494e-8448-f6dba7cc16ea` in all systemd-boot entries.
- Stack: TLP 1.11.0 (enabled/active), `tlp-pd` (backend for the
  power-profiles-daemon D-Bus API used by the Waybar profile switcher;
  the real `power-profiles-daemon` package is not installed), UPower 1.91.5,
  systemd-logind, hypridle 0.1.8.
- TLP profile mapping (`tlp(8)`): `performance` uses `_AC` parameters,
  `balanced` uses `_BAT`, `power-saver` uses `_SAV` and falls back to `_BAT`
  for settings without a `_SAV` variant. Switching in Waybar calls
  `tlp <profile>` through `tlp-pd`.
- `tlp-pd.service` is disabled in `systemctl` terms but runs: it is a
  `Type=dbus` unit with a `net.hadess.PowerProfiles` activation file, so it
  starts on first use (Waybar at session start). TLP's “not enabled” warning
  is cosmetic. `tlpctl get` shows the active profile.
- Intel Rapid Start is not available on this machine — see below.

## Battery charge limit

- `BAT0` sysfs: `charge_control_start_threshold`, `charge_control_end_threshold`,
  `charge_behaviour` (`auto` / `inhibit-charge` / `force-discharge`).
- `/etc/udev/rules.d/99-battery-charge-control.rules` (on `add` of `BAT0`)
  chgrps these three files to `wheel` and adds `g+w`, so `bonnee` writes them
  without root. Mode becomes `-rw-rw-r-- root wheel`.
- **Waybar `custom/charge`** (in `group/power`, between `battery` and
  `battery#power`) runs `~/.config/waybar/scripts/charge-limit.sh`,
  which writes sysfs directly and refreshes the module with `SIGRTMIN+9`:
  | Action | Effect |
  |---|---|
  | scroll | end threshold ±5 % (20–100); start = end − 5; 100 = no limit (0/100) |
  | click | toggle `inhibit-charge` (hold: run on AC, battery neither charges nor drains) |
  Display: `󰂁 <end>%` with `@color4` top/bottom borders (limit), `󰂃 hold`
  with `@color3` borders, dimmed `󰁹` (off); no background fill and square
  corners (`border-radius: 0`). Styles are `#custom-charge.{on,hold,off}` in `style.css`.
  The `battery` module has no charge actions; its left click opens/closes the
  drawer (`click-to-reveal`).
- The script writes `end` before `start` when raising and `start` before `end`
  when lowering (start must stay below end).
- State lives in `~/.local/state/charge-limit/limit` (100 = off); it is
  written on every scroll.
  `~/.config/systemd/user/charge-limit-restore.service` (enabled,
  `default.target`) runs `charge-limit.sh restore` at login and re-applies the
  saved limit. Hold is not saved or restored.
- TLP does not manage thresholds: the `START_/STOP_CHARGE_THRESH_BAT0` and
  `RESTORE_THRESHOLDS_ON_BAT` lines in `/etc/tlp.d/10-custom.conf` are
  commented out (2026-12-04). Before that, TLP set 79/80 at boot and the values
  read 0/100 later; UPower (started 19 s after TLP, its limit disabled) is
  assumed to have reset them (not confirmed).
- UPower's own limit (`ChargeThresholdEnabled`, polkit
  `org.freedesktop.UPower.enable-charging-limit`, `allow_active=yes`) is
  disabled and not used; it supports on/off only, at fixed values. Enabling
  it would write its own values over the script's.
- Not verified: whether `inhibit-charge` survives suspend/resume, and whether
  UPower rewrites thresholds at boot before the login restore runs (restore
  runs after it, at login).

## Idle flow and hypridle

hypridle 0.1.8 is the idle manager. Config: `~/.config/hypr/hypridle.conf`
(the default path; the unit runs plain `/usr/bin/hypridle`). Commands use
absolute paths: hyprlang treats `$NAME` as its own variables, and the service
does not rely on `PATH`.

| Event | Condition | Command |
|---|---|---|
| logind Lock (`lock_cmd`) | — | `~/.local/bin/lockw.sh` |
| 300 s idle | `! can_dpms.sh` (no retry) | `swaymsg "output * dpms off"` |
| activity after the 300 s action ran | — | `swaymsg "output * dpms on"` |
| 330 s idle | — | `loginctl lock-session` |
| 600 s idle | `! can_sleep.sh`, `condition_retry = 60` | `systemctl suspend-then-hibernate` |
| PrepareForSleep (`before_sleep_cmd`) | — | `loginctl lock-session` |
| after sleep (`after_sleep_cmd`) | — | `sleep 1; swaymsg "output * dpms on"; swaymsg "output * power on"` |

- Idle timings: screen off at 5 min, lock at 5.5 min, suspend at 10 min.
- Locking goes through logind: the 330 s listener and `before_sleep_cmd` run
  `loginctl lock-session`; hypridle receives the `Lock` signal of its session
  and runs `lock_cmd`. hypridle resolves the session with
  `GetSession("auto")`; from the user manager this is the tty1 session
  (`/org/freedesktop/login1/session/_350`, session 50 on 2026-12-10), the
  same one `loginctl` resolves from a user service.
- `condition_cmd` runs via `/bin/sh -c` when the timeout fires: exit 0 runs
  `on-timeout`, non-zero defers it. With `condition_retry` set, hypridle
  re-runs the condition every N seconds while the user stays idle (checked on
  its ~5 s event-loop tick); without it, a blocked action waits for the next
  idle stretch. `on-resume` runs only if that listener's `on-timeout` actually
  ran, so a skipped screen-off never triggers a `dpms on`.
- The 600 s listener therefore re-checks playback every 60 s and suspends at
  the first check after playback stops (there is no grace period after
  playback ends). The 300 s listener has no retry: if music plays on an
  external sink at 300 s, the screen stays on for the rest of that idle
  stretch.
- hypridle honors Wayland idle inhibitors, `org.freedesktop.ScreenSaver`
  inhibits (it owns that name on the session bus) and systemd `idle`
  inhibitors; no listener sets `ignore_inhibit`.
- `ext_idle_notifier_v1` is bound at v2 (Sway 1.12 / wlroots 0.20).
- Sleep and the lock: `inhibit_sleep = 1`. hypridle holds a logind `sleep`
  delay lock (`systemd-inhibit --list`: WHO `hypridle`, MODE `delay`). On
  PrepareForSleep it spawns `before_sleep_cmd` asynchronously and releases the
  lock right away; it does not wait for the locker. Value `3` (and the
  lock-aware branch of the default `2`) need `hyprland-lock-notify-v1`, which
  Sway does not provide (hypridle logs `Compositor is missing
  hyprland-lock-notify-v1!`); with `3` hypridle would take no delay lock at
  all. Consequence: swaylock is not guaranteed to be up before the machine
  suspends (swayidle `-w` waited for `lockw.sh`); tracked in `TODO.md`.
- `lockw.sh` runs `swaylock -f` with pywal colors and has a `pgrep -x swaylock`
  guard, so the 330 s lock, a manual `loginctl lock-session` and the
  before-sleep lock never start a second locker.
- `can_dpms.sh` exits 0 (skip DPMS off) only when any local MPRIS player is playing
  (`playerctl -a -i kdeconnect status`) and the default sink looks external; otherwise it exits 1, so on the internal eDP-1
  panel `dpms off` runs.
- `can_sleep.sh` exits 0 when any local MPRIS player reports `Playing`
  (`playerctl -a -i kdeconnect status`; plain `playerctl status` queries only
  one player),
  1 otherwise, 2 if
  `playerctl` is missing (`! can_sleep.sh` then defers forever).
- Both skip KDE Connect players (`-i kdeconnect`): kdeconnectd mirrors the
  players of paired devices (the phone, the other PC) as local MPRIS players
  named `kdeconnect.mpris_*` with Identity e.g. `Spotify - arch23`. Without
  the filter, music playing on arch23 kept t490 awake (seen 2026-12-11).
  `playerctl -a -i kdeconnect status` lists only this machine's players.

### Service wiring

- The packaged unit `/usr/lib/systemd/user/hypridle.service` is used
  (`PartOf=`/`After=`/`WantedBy=graphical-session.target`,
  `ConditionEnvironment=WAYLAND_DISPLAY`, `Restart=on-failure`).
- Drop-in `~/.config/systemd/user/hypridle.service.d/sway-session.conf` adds
  `PartOf=sway-session.target` and replaces the install target with
  `WantedBy=sway-session.target` (`WantedBy=` reset first). `systemctl --user
  enable hypridle` creates
  `~/.config/systemd/user/sway-session.target.wants/hypridle.service`, so it
  starts when Sway starts `sway-session.target` after `uwsm finalize`.
  It must not be wanted by `graphical-session.target`: under uwsm that target
  is reached before the compositor is ready (see `session.md`).
- hypridle replaced swayidle on 2026-12-10; `swayidle.service`,
  `swayidle_tick.sh` and `dpms-on-if-off` were deleted on 2026-12-10.
- On arch23, `gamepad-idle-reset.service` restarts `hypridle.service` (at most
  once a minute) on controller input, because sway does not count gamepad input
  as activity; the restart re-arms hypridle's timers.

## Sleep operation and triggers

- The sleep operation is `suspend-then-hibernate`, with
  `/etc/systemd/sleep.conf.d/50-hibernate-delay.conf` setting
  `HibernateDelaySec=12h`.
- `/etc/systemd/logind.conf.d/50-suspend-then-hibernate.conf` sets
  `HandlePowerKey`, `HandleSuspendKey`, `HandleLidSwitch`, and
  `HandleLidSwitchExternalPower` to `suspend-then-hibernate`. The main
  `/etc/systemd/logind.conf` still has `suspend` for those keys and
  `HandlePowerKeyLongPress=hibernate`; the drop-in is parsed later and
  overrides the four keys. Long press remains hibernate.
- `~/.local/bin/pwrmenu.sh` “Suspend” calls
  `systemctl suspend-then-hibernate`; “Hibernate” calls `systemctl hibernate`.
- hypridle's 600 s listener calls `systemctl suspend-then-hibernate`.
- The legacy i3 config (`~/.config/i3/config`, not used by the current Sway
  session) has the same suspend binding updated.
- A bare `systemctl suspend` is still plain suspend; use
  `systemctl suspend-then-hibernate` for the 12 h behavior.

### IdleAction

- `IdleAction` is unset, so logind uses the default `ignore`.
- hypridle does not set a logind idle hint, and logind idle actions are not
  used. `IdleAction` should stay unset: hypridle
  owns idle policy and is media-aware, while logind handles hardware events
  (lid, power key, suspend key).

## Hibernate delay details

- Drop-ins are parsed after `/etc/systemd/sleep.conf`, so the effective value
  is 12 h.
- **Gotcha:** `/etc/systemd/sleep.conf` line 27 still contains
  `HibernateDelaySec=1min` from a test. The drop-in overrides it, but the
  duplicate is a trap; remove it (tracked in `TODO.md`).
- `systemd-suspend-then-hibernate.service` is stock. With a battery it
  hibernates earlier than the delay if the battery drops below 5%
  (`systemd-sleep.conf(5)`). UPower's `CriticalPowerAction=Auto`
  (`PercentageAction=2%`) is therefore safe.
- A manual wake before 12 h cancels the pending hibernate; the machine resumes
  and the idle logic starts a new 12 h window on the next suspend.
- A spurious wake also cancels the pending hibernate. On Oct 14 the
  `suspend-then-hibernate` operation woke after ~80 s; the journal shows
  `typec port1-partner: PM: parent port1 should not be sleeping`, and the
  operation returned `suspend-then-hibernate` instead of hibernating.

## Sleep hooks

- `/usr/lib/systemd/system-sleep/`: `sysstat.sleep`, `tlp`.
- `suspend.target.wants` contains only `linux-enable-ir-emitter.service`
  (enabled). It runs `modprobe uvcvideo` then `linux-enable-ir-emitter run`,
  requires `dev-video2.device`, and is pulled in for suspend, hibernate,
  hybrid-sleep, and suspend-then-hibernate.
- `systemd-suspend.service` has no local override (stock).

## Media pause before sleep

`/etc/systemd/system/playerctl-pause.service` is a system oneshot
(`Type=oneshot`, `User=bonnee`, `Before=sleep.target`,
`WantedBy=sleep.target`) that runs `playerctl -a -i kdeconnect pause` as
`bonnee` against the user bus (`XDG_RUNTIME_DIR=/run/user/1000`,
`DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus`), then drains:
the drop-in `10-drain.conf` (same file on both hosts, 2026-12-11) waits until
no player reports `Playing` (max 3 s), then 1 s more (`TimeoutStartSec=10s`).
The base unit's fixed 0.5 s was too short: audio was still in the buffer at
suspend and the sound card looped it a few times.
`-i kdeconnect` keeps it from pausing other devices' playback that KDE Connect
mirrors here. On t490 the base unit still carries the old UID-123 paths and
`ExecStart`; drop-ins override them: `10-drain.conf` (the drain above) and
`20-uid-kdeconnect.conf` (UID-1000 environment, new
`ExecStart`; applied 2026-12-11 after the UID change 123 -> 1000 had left it
failing with `D-Bus socket address not found`). A healthy run with nothing
playing locally logs `No players found`. It runs before
`systemd-suspend.service`, `systemd-hibernate.service`, and
`systemd-suspend-then-hibernate.service` (all are `After=sleep.target`) and
before `user.slice` is frozen, so it covers manual, lid, power-key, and
automatic sleep. The process runs as `bonnee`, not root. hypridle's
`before_sleep_cmd` only locks.

On arch23 (installed 2026-12-11) the unit is a single file with the UID-1000
environment and `-i kdeconnect` built in, plus a `10-drain.conf` drop-in that
replaces the fixed 0.5 s wait: it polls until no local player reports
`Playing` (max 3 s), then sleeps 1 s for PipeWire to drain
(`TimeoutStartSec=10s`); with only 0.5 s the sound card kept looping the last
buffer after suspend there. t490 keeps the fixed 0.5 s wait. Neither host's
`/etc` files are in the dotfiles repo.

`systemctl start playerctl-pause.service` runs it on demand (pauses current
players); `systemctl status playerctl-pause.service` shows the last run.

## Known issues

### Mangled analog audio outside performance mode (2026-11-06)

On the built-in speakers/headphones (Realtek ALC257, `snd_hda_intel` on
`00:1f.3`), playback is garbled whenever the Waybar profile is not
`performance`. Cause: TLP's Intel HDA power saving is enabled only in the
non-performance profiles.

- `/etc/tlp.d/10-custom.conf` has `SOUND_POWER_SAVE_ON_AC=0`,
  `SOUND_POWER_SAVE_ON_BAT=1`, `SOUND_POWER_SAVE_CONTROLLER=Y`.
- `performance` uses the `_AC` values → `power_save=0`, clean audio.
- `balanced` uses `_BAT` and `power-saver` inherits `_BAT` → TLP writes
  `power_save=1`, and with `power_save_controller=Y` the HDA controller
  runtime-suspends too. Observed live: profile `balanced`/BAT on battery,
  `power_save=1`, `power_save_controller=Y`.
- The kernel default is `power_save=0`, so the `1` is written by TLP, not the
  module.
- `journalctl -k` has `snd_hda_intel 0000:00:1f.3: Unstable LPIB (261256 >=
  8192); disabling LPIB delay counting` (2026-10-27), a symptom of the
  controller's position register misbehaving around low-power transitions.
- `pw-top` showed `ERR 0` while capture/playback ran, so this is below the
  PipeWire graph (not xruns); it tracks the power-save setting.

Fix: disable TLP sound power save on battery as well (staged
`/tmp/opencode/20-audio-no-powersave.conf`):

```sh
sudo install -m 644 /tmp/opencode/20-audio-no-powersave.conf /etc/tlp.d/20-audio.conf
sudo tlp start   # or toggle the Waybar profile away and back
cat /sys/module/snd_hda_intel/parameters/power_save   # expect 0
```

Do not "fix" it by staying in performance mode: that also forces AC CPU,
Wi-Fi and PCIe settings on battery.

### Suspend-entry delay

On Oct 19 00:31 the auto-suspend spent 41.9 s between
`Freezing user space processes` (monotonic 372326.768) and
`Freezing user space processes completed (elapsed 0.001 seconds)`
(monotonic 372368.670). That is two `pm_freeze_timeout` windows
(`/sys/power/pm_freeze_timeout` = 20000 ms). The machine then entered S3, and
the morning wake was ~1 s. No `refusing to freeze` lines were logged for this
event. At the time, `kworker/u33:1+i915_flip` was in D-state (possibly
unrelated).

It recurred on Oct 23 16:17 (power-key suspend): 43.6 s between
`PM: suspend entry (deep)` (monotonic 422132.369) and
`Freezing user space processes` (422175.987); the freeze itself then took
0.005 s, and the suspend unit consumed 44.897 s wall clock. The wake was fast.
The delay is in the suspend path, not resume. If it recurs, check
`journalctl -k -b | grep -A3 'refusing to freeze'` and inspect D-state tasks.

### Stale SWAYSOCK after a Sway restart

User services inherit `SWAYSOCK` when they start. After the Sway session
restarted on 2026-10-21, the idle manager (then swayidle) and
`libinput-gestures.service` still pointed at the dead
`/run/user/123/sway-ipc.123.2205.sock`; their `swaymsg` children failed with
`Unable to connect ...` after every resume, so the after-resume and DPMS
commands were no-ops. `hypridle.service` runs `swaymsg` the same way. If a
service survives a Sway restart, restart it:
`systemctl --user restart hypridle.service libinput-gestures.service`.

### Resume input/lock delay (2026-10-23)

On the 16:27 wake, `PM: suspend exit` → `user.slice` thawed took 0.8 s, but the
caps-lock LED stayed off while the lock screen was up (it works normally) and the
`gkr-pam` keyring unlock was 4.36 s after resume. That indicates the keyboard
input path was not active during the stall. The keyboard path is kmonad's virtual
`t490` device (the physical `AT Translated Set 2 keyboard` is grabbed by kmonad).

A `kmonad@t490.service` restart in the swayidle `after-resume` command was
added on 2026-10-23 and removed again on 2026-11-10 (dotfiles commit
`543f7b70`). hypridle's `after_sleep_cmd` does not restart kmonad either.

### SD card reader lost after resume (2026-11-02)

The RTS522A reader drops its card after S3 resume and after idle/runtime
suspend (`mmc0: error -110 doing runtime resume`, then
`mmc0: card ... removed`; the slot then looks dead until the host is
rebound). Mitigated by an udev rule that keeps the PCI function
runtime-active plus a `post` sleep hook that rebinds the host — see
`sdcard-reader.md`.

### Resume maintenance catch-up

`man-db`, `btrbk`, `logrotate`, and `snapper-timeline` are `OnCalendar`
timers and catch up on resume. On Oct 19 07:26 the kernel/session resume took
~1 s, then `btrbk-backup` ran 12.9 s and `man-db` ran 24.2 s (22.4 s CPU,
263 MB), followed by another btrbk run at 07:30. This is the slow wake that
was investigated; the decision was to leave the timers as-is. Details and the
timer table are in `maintenance.md`.

### Intel Rapid Start

Not available on this T490:

- no partition with GPT type `d3bfe2de-3daf-11df-ba40-e3a556d89593`;
- no `Rapid Start` / `IRST` strings in ACPI tables, dmesg, or EFI variables;
- NVMe-only (WD SN810); Intel Rapid Storage Technology (storage/Optane) is a
  different feature.

Use `suspend-then-hibernate`; the BIOS setting itself was not inspected (the
BIOS `Config -> Power` menu is the place to confirm).

### TPM wedged after hibernation resume (2026-10-24)

- Several SSH identities are TPM-sealed: `~/.ssh/{github,gitlab,codeberg,srht,t490,cloud.polito}.tpm`
  with public halves in the matching `.pub`; no private-key file exists for
  them. `ssh-tpm-agent` serves them on `$XDG_RUNTIME_DIR/ssh-tpm-agent.sock`
  (user socket `ssh-tpm-agent.socket`, enabled in `sockets.target.wants`).
- On 2026-10-24 the second hibernate of the day (`systemctl hibernate` 13:07,
  resumed 15:13:31) left the TPM unresponsive. Seven seconds after
  `PM: hibernation: hibernation exit` the kernel logged
  `tpm tpm0: NULL Seed name comparison failed`, and afterwards every TPM
  command returned EIO 5 (`tpm2_getrandom`, reads of `/dev/tpmrm0` and
  `/dev/tpm0`). `ssh-tpm-agent` failed every signature with
  `failed creating primary key: read /dev/tpmrm0: input/output error`; `ssh`
  reported `agent refused operation` and GitHub rejected the key. HTTPS to
  GitHub was unaffected. The earlier hibernate of the same day (13:03 resume)
  was fine; the cause of the wedge is not known.
- The session hung after this and the machine was force-rebooted with
  7× Ctrl-Alt-Del (`Forcibly rebooting: Ctrl-Alt-Del was pressed more than
  7 times within 2s`, 15:20:22). The TPM answered normally on the next boot;
  a driver unbind/rebind was not tried.
- That reboot came up without a user manager, so `ssh-tpm-agent` was absent;
  starting it by hand (`setsid ssh-tpm-agent </dev/null &`) restored the socket.
  The manager was restored on the same day with `sudo loginctl enable-linger
  bonnee` — see "Missing user manager (linger off)" below.

### Missing user manager (linger off, 2026-10-24)

- Lingering is enabled: `/var/lib/systemd/linger/bonnee` exists (created
  2026-10-24 15:30), `loginctl show-user bonnee` reports `Linger=yes`, and
  `user@1000.service` runs. The manager appears as a `manager-early` session
  (`Class=manager-early`, no TTY, no seat).
- The tty logins themselves stay `Class=user-light` (`Service=login`;
  `Type=wayland` once sway has started). User-light sessions do not activate a
  manager (systemd 262 `NEWS`), and nothing else starts it without linger, so
  the user bus is absent and `systemctl --user` fails with
  `Failed to connect to user scope bus via local transport: No such file or
  directory`. Everything in the user slice then stays down: `ssh-tpm-agent`,
  the idle manager, `kmonad@t490`, `pipewire`, rclone mounts,
  `sway-session.target`.
- Symptom before linger was re-enabled at 15:30: sway started from tty1 but ran
  with no hardware — `swaymsg -t get_outputs` returned `[]`, `get_seats`
  reported capabilities 0 and no devices — while `eDP-1` was connected,
  `card1` could be opened and `drmSetMaster` succeeded, and input nodes were
  readable. Clients still connected (Alacritty instances stayed alive), so the
  panel simply kept showing the console and the compositor looked hung. A later
  start attempt exited during startup instead.
- After enabling linger, a sway started from tty1 came up normally: `eDP-1`
  1920x1080, seat capabilities 3, waybar, swayidle, and kmonad's `t490` virtual
  keyboard present.
- Assumption: that the missing manager itself caused the blind compositor is
  not proven; the same period had VT switches between tty1/tty2/tty3 and sway
  may have started while its session was not the seat's active one. wlroots does
  not re-acquire DRM/input devices when a session activates later, so a
  compositor that starts without them stays blind until restarted. Check the
  cause properly if it repeats.
- The system side of systemd stayed responsive throughout: `systemctl`,
  `loginctl`, `busctl`, `journalctl` answered in milliseconds, no failed system
  units, no pending jobs. Privileged `systemctl` calls need polkit, and commands
  typed on a tty whose foreground process is a blind sway never reach the shell
  — both look like "systemd hangs".

## Useful commands

```sh
systemctl suspend-then-hibernate
systemctl hibernate
systemd-analyze cat-config systemd/sleep.conf
systemd-analyze cat-config systemd/logind.conf
cat /sys/power/state /sys/power/mem_sleep /sys/power/disk
journalctl -k -b | grep -E 'PM: suspend|Freezing'
systemctl --user restart hypridle.service libinput-gestures.service  # after a Sway restart
loginctl lock-session          # hypridle lock_cmd -> lockw.sh
journalctl --user -u hypridle -b   # registered listeners, condition_cmd results
systemd-inhibit --list         # hypridle's sleep delay lock
loginctl show-user bonnee -p Linger State Service   # linger / user manager state
playerctl -a status
```
