#!/bin/sh
# Runtime state and rotating logs stay in RAM.
RUNDIR=/tmp/kdash-public
PROC=/proc
LOCK="$RUNDIR/lock"
LOG="$RUNDIR/dashboard.log"
MAX_LOG=65536
STOPPING=0
CHILD=
CHILD_ID=
UNCERTAIN=0
SAVED_SS=
SET_SS=0
CAPTURE=/dev/null
umask 077
EXPECTED_UID=0
private_dir() {
    [ ! -L "$1" ] || return 1
    if [ ! -e "$1" ]; then mkdir "$1" || return 1; fi
    [ -d "$1" ] && [ ! -L "$1" ] || return 1
    D_META=$(ls -ldn "$1" 2>/dev/null | awk '{print substr($1,1,10) " " $3}')
    [ "$D_META" = "drwx------ $EXPECTED_UID" ] || [ "$D_META" = "drwx--S--- $EXPECTED_UID" ]
}
private_dir "$RUNDIR" || { echo 'BLOCKED: runtime directory must be root-owned private 0700/2700, not symlink'; exit 2; }
identity() {
    case "$1" in ''|*[!0-9]*) return 1;; esac
    [ "$1" -gt 1 ] || return 1
    [ -r "$PROC/$1/stat" ] || return 1
    I_STAT=$(cat "$PROC/$1/stat" 2>/dev/null) || return 1
    I_TAIL=${I_STAT##*) }
    set -- $I_TAIL
    [ "$#" -ge 20 ] || return 1
    [ "$1" != Z ] || return 1
    shift 19
    case "$1" in ''|*[!0-9]*) return 1;; esac
    I_BOOT=$(cat "$PROC/sys/kernel/random/boot_id") || return 1
    [ -n "$I_BOOT" ] || return 1
    printf '%s:%s\n' "$I_BOOT" "$1"
}
zombie() {
    [ -r "$PROC/$1/stat" ] || return 1
    Z_STAT=$(cat "$PROC/$1/stat") || return 1
    Z_TAIL=${Z_STAT##*) }
    case "$Z_TAIL" in Z\ *) return 0;; esac
    return 1
}
matching() { M_NOW=$(identity "$1") && [ "$M_NOW" = "$2" ]; }
log() {
    if [ -f "$LOG" ] && [ "$(wc -c < "$LOG")" -ge "$MAX_LOG" ]; then
        mv -f "$LOG" "$LOG.1"
    fi
    L_UP=$(cut -d ' ' -f 1 "$PROC/uptime" 2>/dev/null)
    printf '%s up=%s %s\n' "$(date '+%Y-%m-%dT%H:%M:%S')" "${L_UP:-unknown}" "$*" >> "$LOG"

}
load_owner() {
    OWNER_PID= OWNER_ID=
    [ -f "$LOCK/owner" ] || return 1
    read -r OWNER_PID OWNER_ID < "$LOCK/owner" || return 1
    matching "$OWNER_PID" "$OWNER_ID"
}
child_alive() { [ -n "$CHILD" ] && matching "$CHILD" "$CHILD_ID"; }
terminate_child() {
    child_alive || return 0
    kill -TERM "$CHILD" 2>/dev/null
    T_N=0
    while child_alive && [ "$T_N" -lt 2 ]; do sleep 1; T_N=$((T_N+1)); done
    child_alive && kill -KILL "$CHILD" 2>/dev/null
    T_N=0
    while child_alive && [ "$T_N" -lt 2 ]; do sleep 1; T_N=$((T_N+1)); done
    if child_alive; then log "BLOCKED child=$CHILD (possibly kernel wait); lock retained"; return 1; fi
    wait "$CHILD" 2>/dev/null
    return 0
}
run() {
    R_LABEL=$1; R_LIMIT=$2; shift 2
    [ "$STOPPING" -eq 0 ] || return 143
    R_START=$(date +%s)
    log "BEGIN phase=$R_LABEL owner=$$"
    R_ERR=/dev/null
    case "$R_LABEL" in display|power-*) R_ERR="$RUNDIR/command.err";; esac
    # Limit regular-file output from the directly exec'd command. No pipeline,
    # process group or untracked stderr collector. Network stderr is discarded.
    R_FILE_LIMIT=8192
    [ "$R_ERR" = /dev/null ] || R_FILE_LIMIT=8
    (ulimit -f "$R_FILE_LIMIT"; exec "$@") >"$CAPTURE" 2>"$R_ERR" &
    CHILD=$!
    CHILD_ID=$(identity "$CHILD")
    if [ -z "$CHILD_ID" ] && kill -0 "$CHILD" 2>/dev/null && ! zombie "$CHILD"; then
        printf '%s\n' "$CHILD" > "$LOCK/unknown-child"
        UNCERTAIN=1; STOPPING=1
        log "BLOCKED child identity unavailable pid=$CHILD; lock retained"
        return 125
    fi
    if [ -n "$CHILD_ID" ]; then
        printf '%s %s\n' "$CHILD" "$CHILD_ID" > "$LOCK/child"
        log "CHILD phase=$R_LABEL pid=$CHILD identity=$CHILD_ID"
    fi
    R_TICKS=0; R_TIMEOUT=0
    while child_alive; do
        if [ "$STOPPING" -ne 0 ] || [ "$R_TICKS" -ge "$R_LIMIT" ]; then
            R_TIMEOUT=1
            R_STAT=$(cat "$PROC/$CHILD/stat" 2>/dev/null)
            R_WCHAN=$(cat "$PROC/$CHILD/wchan" 2>/dev/null)
            log "TIMEOUT phase=$R_LABEL child=$CHILD stat=${R_STAT%% *} state=${R_STAT##*) } wchan=$R_WCHAN"
            terminate_child || { STOPPING=1; return 125; }
            break
        fi
        sleep 1
        R_TICKS=$((R_TICKS+1))
    done
    if [ "$R_TIMEOUT" -eq 1 ]; then
        R_RC=124
        [ "$STOPPING" -eq 0 ] || R_RC=143
    else
        wait "$CHILD"; R_RC=$?
    fi
    rm -f "$LOCK/child"
    CHILD= CHILD_ID=
    log "END phase=$R_LABEL rc=$R_RC elapsed=$(( $(date +%s) - R_START ))s"
    if [ "$R_ERR" != /dev/null ] && [ -s "$R_ERR" ]; then
        R_SUMMARY=$(head -c 256 "$R_ERR" | tr '\n\r' '  ' | tr -cd '[:print:]')
        log "ERROR phase=$R_LABEL detail=$R_SUMMARY"
        rm -f "$R_ERR"
    fi
    return "$R_RC"
}
cleanup() {
    trap '' INT TERM
    [ "$UNCERTAIN" -eq 0 ] || return
    terminate_child || return
    CHILD= CHILD_ID=
    # Restore only a value successfully read and changed by this invocation.
    STOPPING=0
    if [ "$SET_SS" -eq 1 ]; then
        run power-restore-ss "$LIMIT" "$LIPC" com.lab126.powerd preventScreenSaver "$SAVED_SS" || log "RESTORE_FAILED property=preventScreenSaver"
    fi
    [ "$UNCERTAIN" -eq 0 ] || return
    terminate_child || return
    rm -f "$NEW" "$CANDIDATE" "$FRAME" "$RUNDIR/redraw"
    if load_owner && [ "$OWNER_PID" = "$$" ]; then
        rm -f "$LOCK/child" "$LOCK/owner"
        rmdir "$LOCK" 2>/dev/null
    fi
    log "EXIT"
    discard_stage
}

power_setup() {
    LIPC_GET=/usr/bin/lipc-get-prop
    CAPTURE="$RUNDIR/value"
    run power-read-ss "$LIMIT" "$LIPC_GET" com.lab126.powerd preventScreenSaver; P_RC=$?
    CAPTURE=/dev/null
    if [ "$P_RC" -eq 0 ]; then
        SAVED_SS=$(cat "$RUNDIR/value")
        if [ "$SAVED_SS" = 0 ] && run power-screensaver "$LIMIT" "$LIPC" com.lab126.powerd preventScreenSaver 1; then
            SET_SS=1
        fi
    fi
    rm -f "$RUNDIR/value"
}

legacy_clear() {
    if [ -e /tmp/kdash.pid ] || [ -d /tmp/kdash-v6/lock ] || [ -d /var/local/kindledash ]; then
        echo 'BLOCKED: previous KindleDash installation or process present'
        return 1
    fi
}

# A single IPv4:port value, never sourced or passed to a shell.
read_server() {
    [ -f "$1" ] && [ ! -L "$1" ] || return 1
    [ "$(wc -c < "$1")" -le 32 ] || return 1
    SERVER=$(LC_ALL=C awk '
        NR > 1 {exit 1}
        {sub(/\r$/, "")}
        !/^[0-9]+[.][0-9]+[.][0-9]+[.][0-9]+:[0-9]+$/ {exit 1}
        {
            split($0, a, /[.:]/)
            for (i=1; i<=4; i++) if (a[i]>255 || a[i] ~ /^0[0-9]/) exit 1
            if (a[1]==0 || a[1]>=224 || a[5] ~ /^0/ || a[5]>65535) exit 1
            if ($0 ~ /^192[.]0[.]2[.]/) exit 1
            print
        }' "$1") && [ -n "$SERVER" ]
}

valid_png() {
    [ -s "$1" ] || return 1
    V_SIZE=$(wc -c < "$1")
    [ "$V_SIZE" -ge 57 ] && [ "$V_SIZE" -le 3145728 ] || return 1
    V_HEAD=$(od -An -tu1 -N29 "$1" | tr '\n' ' ' | awk '{$1=$1;print}')
    [ "$V_HEAD" = '137 80 78 71 13 10 26 10 0 0 0 13 73 72 68 82 0 0 4 48 0 0 5 168 8 0 0 0 0' ] || return 1
    V_END=$(tail -c 12 "$1" | od -An -tu1 | tr '\n' ' ' | awk '{$1=$1;print}')
    [ "$V_END" = '0 0 0 0 73 69 78 68 174 66 96 130' ]
    # Header/end/size guard only; full IDAT decode and CRC need server validation.
}

discard_stage() {
    case "$HERE" in "$RUNDIR"/code.*)
        rm -f "$HERE/refresh.sh" "$HERE/runtime.sh"
        rmdir "$HERE" 2>/dev/null;; esac
}
