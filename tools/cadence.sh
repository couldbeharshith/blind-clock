#!/bin/sh
set -eu
test ! -e /dev/name/local/blindclock.v2
program=./bc-cadence
if test "$1" = combined; then
    program=./bc-combined
    shift
fi
for pair in "$@"; do
    ./blindclockd & pid=$!
    trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
    sleep 1
    kill -0 "$pid"
    "$program" "${pair%??}" "${pair#??}"
    kill "$pid"
    wait "$pid" || true
    trap - EXIT
done
