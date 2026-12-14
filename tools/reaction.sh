#!/bin/sh
set -eu
test ! -e /dev/name/local/blindclock.reaction.v1 || exit 1
cleanup() {
    for pid in ${worker:-} ${server:-}; do
        kill "$pid" 2>/dev/null || :
        wait "$pid" 2>/dev/null || :
    done
}
trap cleanup EXIT
for mode in idle busy raised; do
    ./bc-probe-server & server=$!
    sleep 1
    arg=
    if test "$mode" != idle; then
        ./bc-latency --worker & worker=$!
    fi
    if test "$mode" = raised; then arg=raised; fi
    ./bc-reaction $arg > "$mode.csv" 2> "$mode.log"
    if test -n "${worker:-}"; then kill -0 "$worker"; fi
    cat "$mode.log"
    cleanup
    worker= server=
done
