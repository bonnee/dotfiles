#!/bin/sh
if ! command -v playerctl &> /dev/null; then
    echo "Error: playerctl is not installed. Please install it."
    exit 2
fi

# -i kdeconnect: KDE Connect mirrors other devices' players (phone, the other PC)
# here; only local playback should keep this machine awake.
if playerctl -a -i kdeconnect status 2> /dev/null | grep -q "Playing"; then
  exit 0
fi
exit 1
