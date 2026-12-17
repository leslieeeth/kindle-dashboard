#!/bin/sh
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
. "$HERE/runtime.sh"
if [ ! -d "$LOCK" ]; then legacy_clear || exit 2; echo STOPPED; exit 0; fi
if ! load_owner; then
    echo 'BLOCKED: orphan/unverified lock; no signals sent, lock retained'
    exit 2
fi
PID=$OWNER_PID; TOKEN=$OWNER_ID
# Recheck identity immediately before signalling. No broad process matching.
matching "$PID" "$TOKEN" && kill -TERM "$PID" || exit 1
N=0
while matching "$PID" "$TOKEN" && [ "$N" -lt 40 ]; do sleep 1; N=$((N+1)); done
if matching "$PID" "$TOKEN" || [ -d "$LOCK" ]; then
    echo 'BLOCKED: shutdown not verified; lock retained; do not restart'
    exit 2
fi
echo STOPPED
exit 0
