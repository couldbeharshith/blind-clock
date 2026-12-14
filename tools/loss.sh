#!/bin/sh
set -eu
test ! -e /dev/name/local/blindclock.v2 || exit 1
cleanup() {
    for pid in ${worker:-} ${server:-}; do
        kill "$pid" 2>/dev/null || :
        wait "$pid" 2>/dev/null || :
    done
}
trap cleanup EXIT
for label in "$@"; do
    case "$label" in
        idle-2-*|busy-2-*) tracks=2 ;;
        idle-32-*|busy-32-*) tracks=32 ;;
        *) exit 2 ;;
    esac
    ./blindclockd & server=$!
    sleep 1
    kill -0 "$server"
    case "$label" in busy-*) ./bc-latency --worker & worker=$! ;; esac
    case "$label" in
        *-p11) on -p 11 ./bc-loss "$tracks" 12 > "$label.csv" 2> "$label-peer.csv" ;;
        *-p10) on -p 10 ./bc-loss "$tracks" 12 > "$label.csv" 2> "$label-peer.csv" ;;
        *) ./bc-loss "$tracks" 12 > "$label.csv" 2> "$label-peer.csv" ;;
    esac
    if test -n "${worker:-}"; then kill -0 "$worker"; fi
    cleanup
    server= worker=
    echo "$label"
done
