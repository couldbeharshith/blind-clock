#!/bin/sh
# Run in a dedicated QNX 8 guest with no existing instance.
set -eu
cd /tmp/blindclock
uname -a
test "$(uname -s)" = QNX
case "$(uname -r)" in 8.0*) ;; *) echo 'Requires QNX 8.0'; exit 1;; esac
test ! -e /dev/name/local/blindclock.v2
./bc-test
start_daemon() {
    ./blindclockd &
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true' EXIT
    sleep 1
    kill -0 "$pid"
}
stop_daemon() {
    kill "$pid"
    wait "$pid" || true
    trap - EXIT
}
start_daemon
./bc-ipc-test
stop_daemon
start_daemon
./bc-demo > trace.jsonl
stop_daemon
start_daemon
./bc-fault
stop_daemon
start_daemon
echo "Single reader"
./bc-latency
stop_daemon
for option in normal priority; do
start_daemon
echo "CPU competition: $option"
./bc-latency --worker &
worker=$!
trap 'kill "$worker" "$pid" 2>/dev/null || true' EXIT
sleep 1
kill -0 "$worker"
if test "$option" = priority; then
    ./bc-latency --priority
else
    ./bc-latency
fi
kill -0 "$worker"
kill "$worker" 2>/dev/null || true
wait "$worker" || true
stop_daemon
done
