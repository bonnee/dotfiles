#!/bin/sh
# pwrmenu.sh - power menu ($mod+Escape).
#
# Power actions go straight to logind with interactive authorization allowed.
# `systemctl reboot` from a keybind has no terminal, so when logind wants a
# password (e.g. another session such as an SSH login is open) it just failed
# silently; this way the polkit agent shows a password prompt instead.

login1() {
	err=$(busctl call --allow-interactive-authorization=yes \
		org.freedesktop.login1 /org/freedesktop/login1 \
		org.freedesktop.login1.Manager "$1" b true 2>&1) ||
		notify-send -u critical -a pwrmenu "$1 failed" "$err"
}

case "$(printf "🔒 Lock\n💤 Suspend\n🛑 Hibernate\n Exit sway\n⏻ Power Off\n🔄 Reboot" | fuzzel --dmenu --minimal-lines --prompt "Power: ")" in
"🔒 Lock") loginctl lock-session ;;
" Exit sway") swaymsg exit ;;
"💤 Suspend") login1 SuspendThenHibernate ;;
"🛑 Hibernate") login1 Hibernate ;;
"⏻ Power Off") login1 PowerOff ;;
"🔄 Reboot") login1 Reboot ;;
esac
