#!/bin/sh
set -eu
test ! -e /dev/name/local/blindclock.v2
test ! -e ready
test ! -e complete
cleanup() {
    for pid in ${witness:-} ${server:-}; do
        kill "$pid" 2>/dev/null || :
        wait "$pid" 2>/dev/null || :
    done
}
trap cleanup EXIT
./blindclockd & server=$!
sleep 1
kill -0 "$server"
./bc-witness > events.csv & witness=$!
sleep 1
kill -0 "$witness"
test -f ready
BC_TRACE_ORIGIN=1 ./bc-adapter < input.csv > puts.csv 2> origin.txt
: > complete
wait "$witness"
witness=
