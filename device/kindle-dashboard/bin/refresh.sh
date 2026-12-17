#!/bin/sh
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
. "$HERE/runtime.sh"
# Only the staged copy runs the loop. No further reads from USB storage.
case "$HERE" in "$RUNDIR"/code.*) ;; *) echo 'Use start.sh'; exit 2;; esac
cd / || exit 1
legacy_clear || { discard_stage; exit 2; }
URL="http://$1/dashboard.png"
WGET=/usr/bin/wget
EIPS=/usr/sbin/eips
LIPC=/usr/bin/lipc-set-prop
INTERVAL=60
LIMIT=10
NEW="$RUNDIR/new.png"; CANDIDATE="$RUNDIR/candidate.png"; FRAME="$RUNDIR/frame.png"
mkdir "$LOCK" 2>/dev/null || { echo 'REFUSED: existing lock; run status.sh'; discard_stage; exit 2; }
SELF_ID=$(identity "$$") || { rmdir "$LOCK"; echo 'ERROR: process identity unavailable'; discard_stage; exit 1; }
printf '%s %s\n' "$$" "$SELF_ID" > "$LOCK/owner" || exit 1
trap 'STOPPING=1' INT TERM
trap cleanup EXIT
COUNT=0
log "START pid=$$ interval=$INTERVAL"
# Allow KUAL to close before the first screen update.
sleep 3
while [ "$STOPPING" -eq 0 ]; do
    rm -f "$NEW"
    if run fetch "$LIMIT" "$WGET" -q -t 1 -T 5 -O "$NEW" "$URL" && valid_png "$NEW"; then
        if [ "$COUNT" -gt 0 ] && [ ! -f "$RUNDIR/redraw" ] && cmp -s "$NEW" "$FRAME"; then
            log "UNCHANGED retaining displayed frame"
            rm -f "$NEW"
        elif mv -f "$NEW" "$CANDIDATE"; then
            rm -f "$RUNDIR/redraw"
            NEXT=$((COUNT+1))
            if [ $((NEXT % 10)) -eq 0 ]; then
                run display "$LIMIT" "$EIPS" -f -g "$CANDIDATE"; RC=$?
            else
                run display "$LIMIT" "$EIPS" -g "$CANDIDATE"; RC=$?
            fi
            if [ "$RC" -eq 0 ]; then
                if mv -f "$CANDIDATE" "$FRAME"; then
                    if [ "$COUNT" -eq 0 ]; then power_setup; fi
                    COUNT=$NEXT
                    log "OK frame=$COUNT last_good=published"
                else : > "$RUNDIR/redraw"; log 'FAIL last-good publish; will retry'; fi
            else : > "$RUNDIR/redraw"; log "FAIL display rc=$RC"; fi
        else log 'FAIL image move'; fi
    else log 'FAIL fetch; retaining current screen'; fi
    [ "$STOPPING" -eq 0 ] || break
    if [ "$COUNT" -eq 0 ]; then log "No initial frame; stopping"; exit 1; fi
    N=0
    while [ "$STOPPING" -eq 0 ] && [ "$N" -lt "$INTERVAL" ]; do sleep 1; N=$((N+1)); done
done
exit 0
