#!/bin/sh
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
. "$HERE/runtime.sh"
if [ ! -d "$LOCK" ]; then legacy_clear || exit 2; echo STOPPED; exit 0; fi
if load_owner; then
    # Redraw after the status overlay, even when the picture is unchanged.
    : > "$RUNDIR/redraw"
    echo "RUNNING pid=$OWNER_PID (liveness only; see RAM phase log for progress)"
    exit 0
fi
echo 'BLOCKED: orphan/unverified lock; do not start or delete lock without inspection'
exit 2
