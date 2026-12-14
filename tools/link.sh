#!/bin/sh
set -eu
test ! -e /dev/name/local/blindclock.v2
./blindclockd &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
sleep 1
kill -0 "$pid"
./bc-link
