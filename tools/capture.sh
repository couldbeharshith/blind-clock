#!/usr/bin/env bash
# Run from Linux after booting a private test VM.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${QNX_IP:?Set QNX_IP to the guest IP}"
: "${QNX_KEY:?Set QNX_KEY to the private key path}"
port=${QNX_PORT:-22}
host=root@$QNX_IP
out=build/evidence-$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$out"
remote() { ssh -i "$QNX_KEY" -p "$port" "$host" "$@"; }
copy() { scp -i "$QNX_KEY" -P "$port" "$@"; }
{
    git rev-parse HEAD
    git status --short
    qcc -V
    make -B
    sha256sum build/bc-* build/blindclockd
} 2>&1 | tee "$out/build.log"
# Evaluate uname on the guest.
# shellcheck disable=SC2016
remote 'test "$(uname -s)" = QNX && case "$(uname -r)" in 8.0*) mkdir -p /tmp/blindclock;; *) exit 1;; esac'
copy build/bc-* build/blindclockd tools/target.sh "$host:/tmp/blindclock/"
remote 'cd /tmp/blindclock && chmod 755 bc-* blindclockd && sh target.sh' 2>&1 | tee "$out/target.log"
copy "$host:/tmp/blindclock/trace.jsonl" "$out/"
python3 tools/check.py "$out/trace.jsonl" | tee "$out/check.log"
echo "Load $out/trace.jsonl in tools/replay.html"
