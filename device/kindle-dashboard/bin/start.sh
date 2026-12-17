#!/bin/sh
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
. "$HERE/runtime.sh"
legacy_clear || exit 2
[ ! -d "$LOCK" ] || { echo 'REFUSED: existing lock; run status.sh'; exit 2; }
read_server "$HERE/../server.txt" || { echo 'Edit server.txt first (IPv4:port)'; exit 2; }
for tool in /usr/bin/wget /usr/sbin/eips /usr/bin/lipc-get-prop /usr/bin/lipc-set-prop; do
    [ -x "$tool" ] || { echo "Missing $tool"; exit 2; }
done
STAGE=$(mktemp -d "$RUNDIR/code.XXXXXX") || exit 1
cp "$HERE/runtime.sh" "$HERE/refresh.sh" "$STAGE/" || exit 1
cd / || exit 1
(
    exec 3>&- 4>&- 5>&- 6>&- 7>&- 8>&- 9>&-
    exec nohup /bin/sh "$STAGE/refresh.sh" "$SERVER"
) </dev/null >/dev/null 2>&1 &
NEWPID=$!
sleep 1
if load_owner && [ "$OWNER_PID" = "$NEWPID" ]; then echo "RUNNING pid=$OWNER_PID"; exit 0; fi
echo 'ERROR: start not verified; run status.sh'
exit 1
