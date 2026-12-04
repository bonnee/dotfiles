#!/bin/sh
# Reset the Digidesign MBox 2 after resume from sleep.
# Does nothing (and succeeds) if the interface is not plugged in.

usbreset 0dba:3000 2>/dev/null
exit 0
