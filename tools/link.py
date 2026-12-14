"""BC-LINK-1. Real host/guest clock brackets and transport, recorded motion."""

import argparse
import study_build
import csv
import math
import ipaddress
import json
from pathlib import Path
import subprocess
import threading
import time
import uuid
import studies

ROOT = studies.ROOT
ORDER = (4, 1, 1, 4, 4, 1)


def now():
    return time.monotonic_ns() // 1_000_000


def points():
    with (ROOT / 'tests/peachtree.csv').open() as f:
        xy = [(float(x), float(y)) for _, x, y in csv.reader(f)]
    return [
        [round((xy[j][k] - xy[300][k]) * 0.3048, 7) for k in range(2)]
        + [round((xy[j][k] - xy[j - 3][k]) * 1.016, 7) for k in range(2)]
        for j in range(300, 380)
    ]


def bracket(stamp):
    a, g, b = stamp
    return g - (a + b) // 2, (b - a + 1) // 2 + 2


def trial(command, width):
    # Load recorded motion before timing begins. Arrival cadence uses absolute releases.
    data = points()
    with subprocess.Popen(
        command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1
    ) as proc:
        proc.stdin.reconfigure(newline="\n")
        watchdog = threading.Timer(35, proc.kill)
        watchdog.start()
        try:

            def receive(tag):
                line = proc.stdout.readline().split()
                if not line or line[0] != tag:
                    raise RuntimeError(f'Expected {tag}, received {line}')
                return line[1:]

            def clock():
                start = now()
                print('clock', file=proc.stdin, flush=True)
                guest = int(receive('clock')[0])
                return [start, guest, now()]

            receive('ready')
            origin = now() + 100
            batches = []
            for base in range(0, 80, width):
                release = origin + 100 * (base + width - 1)
                while now() < release:
                    time.sleep(max(0, (release - now()) / 1000))
                before = clock()
                offset, error = bracket(before)
                payload = []
                for j in range(base, base + width):
                    payload.append(
                        ' '.join(map(str, ['put', origin + j * 100 + offset, error, *data[j]]))
                    )
                sent = now()
                proc.stdin.write('\n'.join(payload) + '\n')
                proc.stdin.flush()
                replies = []
                for _ in payload:
                    row = receive('put')
                    replies.append([*map(int, row), now()])
                batches.append(dict(before=before, sent=sent, replies=replies, after=clock()))
            print('end', file=proc.stdin, flush=True)
            end = receive('end')
            if proc.wait(timeout=5):
                raise RuntimeError('guest client failed')
            return dict(
                width=width,
                origin=origin,
                batches=batches,
                end=[*map(int, end[:5]), *map(float, end[5:])],
            )
        finally:
            watchdog.cancel()
            if proc.poll() is None:
                proc.kill()


def capture(ip, folder):
    folder.mkdir(parents=True, exist_ok=False)
    opts = studies.pinned_options()
    remote = '/tmp/link-' + uuid.uuid4().hex
    host = 'root@' + str(ip)
    command = ['ssh', *opts, host]
    subprocess.run([*command, 'mkdir ' + remote], check=True, cwd=ROOT)
    files = [ROOT / 'build' / n for n in ('blindclockd', 'bc-link')]
    study_build.prepare(folder, files, 'link.sh')
    studies.write_manifest(files, folder)
    subprocess.run(
        ['scp', '-O', *opts, *files, 'tools/link.sh', host + ':' + remote + '/'],
        cwd=ROOT,
        check=True,
    )
    for i, width in enumerate(ORDER):
        data = trial(
            [*command, f'cd {remote} && chmod +x blindclockd bc-link && sh link.sh'], width
        )
        (folder / f'run{i+1}.json').write_text(json.dumps(data, indent=1) + '\n')
        print('captured', i + 1, width, data['end'], flush=True)


def lifetime(speed, age, spread):
    # Independent scalar check of the configured 2 m budget.
    room = 1.75 - speed * spread / 2000
    if room <= 0:
        return 0
    return max(0, min(750, int(1000 * (math.sqrt(1 + 8 * room) - 1) / 4 - age)))


def audit(data, width):
    origin = data['origin']
    assert data['width'] == width and len(data['batches']) * width == 80
    reports = points()
    rtt = []
    elapsed = []
    remaining = []
    gains = []
    bad = 0
    last = origin
    prev_guest = 0
    for i, batch in enumerate(data['batches']):
        before, after = batch['before'], batch['after']
        assert last <= before[0] <= before[2] <= batch['sent']
        assert before[0] >= origin + 100 * ((i + 1) * width - 1)
        assert prev_guest <= before[1] <= after[1]
        offset, error = bracket(before)
        other, extra = bracket(after)
        bad += abs(offset - other) > error + extra
        rtt.extend([before[2] - before[0], after[2] - after[0]])
        assert len(batch['replies']) == width
        last = batch['sent']
        prev_guest = before[1]
        for j, row in enumerate(batch['replies']):
            seq, dispatch, lo, hi, left, gain, reasons, received = row
            assert seq == i * width + j + 1 and last <= received <= after[0]
            assert prev_guest <= dispatch <= after[1]
            due = origin + 100 * (seq - 1)
            nominal = dispatch - due - offset
            assert (lo, hi) == (max(0, nominal - error), nominal + error) and hi >= lo
            speed = math.hypot(*reports[seq - 1][2:])
            assert left == lifetime(speed, hi, hi - lo)
            assert left + gain == lifetime(speed, (hi + lo) / 2, 0)
            assert bool(reasons & 2) == (left == 0)
            remaining.append(left)
            gains.append(gain)
            elapsed.append(received - due)
            last, prev_guest = received, dispatch
        assert last <= after[0] <= after[2]
        last, prev_guest = after[2], after[1]
    deadline, read, done, mask, flags, x, y, radius = data['end']
    assert read >= prev_guest
    assert (
        deadline == dispatch + left
        and read >= deadline
        and done >= read
        and mask == 8
        and flags & 2
    )
    t = (hi + read - dispatch) / 1000
    mid = ((hi + lo) / 2 + read - dispatch) / 1000
    px, py, vx, vy = reports[-1]
    assert abs(x - px - vx * mid) < 1e-6 and abs(y - py - vy * mid) < 1e-6
    assert abs(radius - (0.25 + speed * (hi - lo) / 2000 + t + 2 * t * t)) < 1e-6
    late = sum(v > 100 for v in elapsed)
    passed = late <= 1 and min(remaining) >= 100 and done - deadline <= 50 and not bad
    return dict(
        passed=passed,
        late=late,
        minimum_ms=min(remaining),
        lag_ms=done - deadline,
        host_ms=studies.triplet(elapsed),
        probe_ms=studies.triplet(rtt),
        max_gain_ms=max(gains),
        disjoint=bad,
    )


def check(folder):
    if not __debug__:
        raise RuntimeError('Assertions required')
    verdict = {1: True, 4: True}
    last = 0
    for i, width in enumerate(ORDER):
        data = json.loads((folder / f'run{i+1}.json').read_text())
        assert data['origin'] > last
        row = audit(data, width)
        last = data['batches'][-1]['after'][2]
        print(i + 1, 'batch', width, json.dumps(row))
        verdict[width] &= row['passed']
    print('Decision', json.dumps(verdict))
    return verdict


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--guest', type=ipaddress.IPv4Address)
    parser.add_argument('--folder', type=Path)
    args = parser.parse_args()
    path = args.folder or (
        ROOT / 'build/link' if args.guest else ROOT / 'submission/evidence/link'
    )
    if args.guest:
        capture(args.guest, path.resolve())
    if not check(path)[1]:
        raise SystemExit('FAIL single-report delivery')
