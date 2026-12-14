#!/bin/sh
# Isolate tracing overhead from the nine timing measurements.
set -eu
cd /tmp/blindclock
test ! -e /dev/name/local/blindclock.v2
for option in normal priority; do
    ./blindclockd &
    daemon=$!
    ./bc-latency --worker &
    worker=$!
    trap 'kill "$worker" "$daemon" 2>/dev/null || true' EXIT
    sleep 1
    tracelogger -w -F 1 -F 2 -s 1.6 -f "$option.kev" &
    logger=$!
    sleep 0.2
    flag=""
    if test "$option" = priority; then flag=--priority; fi
    ./bc-latency $flag &
    reader=$!
    echo "trial $option $daemon $worker $reader"
    wait "$reader"
    wait "$logger"
    kill -0 "$worker"
    kill "$worker" "$daemon"
    wait "$worker" || true
    wait "$daemon" || true
    trap - EXIT
done

