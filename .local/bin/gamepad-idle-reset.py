#!/usr/bin/env python3
"""Treat controller input as user activity for swayidle.

sway only counts keyboard/mouse/touch as activity, so playing with a controller
lets swayidle turn the screens off, lock, and suspend. This watches every
gamepad/joystick (including Sunshine's virtual pads) and, on real input,
restarts swayidle.service (at most once a minute), which re-arms its timers,
the same trick swayidle_tick.sh uses.
"""
import select, subprocess, time
import evdev
from evdev import ecodes as e

RESET_EVERY = 60      # seconds between swayidle restarts while playing
RESCAN_EVERY = 3      # seconds between hotplug scans
STICK_THRESHOLD = 0.5 # fraction of half-range a stick must move (ignores drift)

def is_gamepad(dev):
    caps = dev.capabilities()
    keys = set(caps.get(e.EV_KEY, []))
    return e.EV_ABS in caps and bool(keys & {e.BTN_SOUTH, e.BTN_JOYSTICK, e.BTN_TRIGGER})

def stick_info(dev):
    info = {}
    for code, absinfo in dev.capabilities(absinfo=True).get(e.EV_ABS, []):
        if code in (e.ABS_X, e.ABS_Y, e.ABS_RX, e.ABS_RY):
            mid = (absinfo.max + absinfo.min) / 2
            info[code] = (mid, (absinfo.max - absinfo.min) / 2 * STICK_THRESHOLD)
    return info

devices = {}   # path -> (device, stick_info)
last_scan = 0
last_reset = 0

def rescan():
    for path in evdev.list_devices():
        if path in devices:
            continue
        try:
            dev = evdev.InputDevice(path)
            if is_gamepad(dev):
                devices[path] = (dev, stick_info(dev))
            else:
                dev.close()
        except OSError:
            pass

def activity(ev, sticks):
    if ev.type == e.EV_KEY and ev.value == 1:
        return True
    if ev.type == e.EV_ABS:
        if ev.code in sticks:
            mid, thr = sticks[ev.code]
            return abs(ev.value - mid) > thr
        return ev.code in (e.ABS_HAT0X, e.ABS_HAT0Y) and ev.value != 0
    return False

while True:
    now = time.monotonic()
    if now - last_scan > RESCAN_EVERY:
        rescan(); last_scan = now
    fds = {d.fd: p for p, (d, _) in devices.items()}
    r, _, _ = select.select(list(fds), [], [], RESCAN_EVERY) if fds else ([], [], time.sleep(RESCAN_EVERY))
    for fd in r:
        path = fds[fd]
        dev, sticks = devices[path]
        try:
            events = list(dev.read())
        except OSError:            # unplugged
            dev.close(); del devices[path]; continue
        if any(activity(ev, sticks) for ev in events) and time.monotonic() - last_reset > RESET_EVERY:
            last_reset = time.monotonic()
            subprocess.run(["systemctl", "--user", "restart", "swayidle.service"])
            subprocess.run(["swaymsg", "output * dpms on"], stdout=subprocess.DEVNULL)
