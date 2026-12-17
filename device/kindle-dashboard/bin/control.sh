#!/bin/sh
# KUAL actions. Keep shell output available for troubleshooting without KUAL.
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
case "$1" in start|stop|status) ;; *) exit 2;; esac
RESULT=$(/bin/sh "$HERE/$1.sh")
RC=$?
printf '%s\n' "$RESULT"
case "$RESULT" in
    RUNNING*) MESSAGE="Running - check the clock for updates" ;;
    STOPPED) MESSAGE="Stopped" ;;
    'Edit server.txt'*) MESSAGE="Edit server.txt (IPv4:port)" ;;
    'Missing '*) MESSAGE="$RESULT" ;;
    'REFUSED:'*) MESSAGE="Already started or locked - check Status" ;;
    *) MESSAGE="Check installation and status before retrying" ;;
esac
if [ -x /usr/sbin/eips ]; then
    /usr/sbin/eips 1 2 "Dashboard: $MESSAGE" || :
fi
exit "$RC"
