"""Fixed-release scheduling sensitivity, six blocks of four conditions."""

import argparse
import study_build
import csv
import ipaddress
from pathlib import Path
import subprocess
import uuid
import studies

ROOT = studies.ROOT
ORDER = '1010 1110 1111 1011 1011 1111 1110 1010 1110 1011 1010 1111 1111 1010 1011 1110 1010 1111 1011 1110 1110 1011 1111 1010'.split()


PAIRS = ['1010', '1110', '1110', '1010'] * 3


def capture(ip, folder, combined=False):
    folder.mkdir(parents=True, exist_ok=False)
    opts = studies.pinned_options()
    remote = '/tmp/cadence-' + uuid.uuid4().hex
    host = 'root@' + str(ip)
    cmd = ['ssh', *opts, host]
    subprocess.run([*cmd, 'mkdir ' + remote], cwd=ROOT, check=True)
    program = 'bc-combined' if combined else 'bc-cadence'
    args = ['combined', *PAIRS] if combined else ORDER
    files = [ROOT / 'build' / n for n in ('blindclockd', program)]
    study_build.prepare(folder, files, 'cadence.sh')
    studies.write_manifest(files, folder)
    subprocess.run(
        ['scp', '-O', *opts, *files, 'tools/cadence.sh', host + ':' + remote + '/'],
        cwd=ROOT,
        check=True,
    )
    with (folder / 'samples.csv').open('wb') as output:
        subprocess.run(
            [
                *cmd,
                f'cd {remote} && chmod +x {program} blindclockd && sh cadence.sh '
                + ' '.join(args),
            ],
            cwd=ROOT,
            stdout=output,
            check=True,
            timeout=200,
        )


def check(folder, combined=False):
    if not __debug__:
        raise RuntimeError('Assertions required')
    with (folder / 'samples.csv').open() as f:
        rows = [list(map(int, row)) for row in csv.reader(f)]
    order = PAIRS if combined else ORDER
    size = 2 if combined else 4
    assert len(rows) == len(order)
    children = set()
    results = {}
    for i, (label, row) in enumerate(zip(order, rows)):
        assert len(row) == (214 if combined else 174) and str(row[0]) + str(row[1]) == label
        assert 3000 <= row[2] < 4000 and row[3] > 0
        elapsed = [v - 20 * j for j, v in enumerate(row[4:154])]
        assert all(a <= b for a, b in zip(row[4:153], row[5:154]))
        due = row[154:174:2]
        assert all(v >= 190 + j * 300 for j, v in enumerate(due))
        lag = [v - d for v, d in zip(row[155:174:2], due)]
        assert min(elapsed + lag) >= 0
        assert all(a <= b - 150 for a, b in zip(row[155:174:2], due[1:]))
        if combined:
            for j in range(10):
                pid, reaped, wake, seq = row[174 + j * 4 : 178 + j * 4]
                assert pid > 0 and pid not in children
                children.add(pid)
                assert (
                    due[j] - 150 <= reaped < due[j] and 300 * j + 215 <= wake <= due[j] + lag[j]
                )
                assert 1 <= seq <= 150
                if seq > 1:
                    assert row[4 + seq - 2] <= due[j] + lag[j]
                if seq < 150:
                    assert row[4 + seq] >= wake
        block = rows[i // size * size : i // size * size + size]
        (base,) = [r for r in block if r[:2] == [10, 10]]
        rate = (row[3] / row[2]) / (base[3] / base[2])
        results.setdefault(label, []).append(
            (elapsed, lag, rate, [b - a for a, b in zip(row[4:153], row[5:154])])
        )
    passed = []
    for label, group in sorted(results.items()):
        assert len(group) == 6
        times = [t for e, _, _, _ in group for t in e]
        lags = [t for _, l, _, _ in group for t in l]
        floor = min(v for _, _, v, _ in group)
        gaps = [g for _, _, _, values in group for g in values]
        good = sum(
            max(e) <= 20 and max(l) <= 50 and v >= 0.8 and (not combined or max(g) <= 30)
            for e, l, v, g in group
        )
        if good == 6:
            passed.append(label)
        print(
            label,
            'writer',
            studies.triplet(times),
            'over20',
            sum(t > 20 for t in times),
            'read',
            studies.triplet(lags),
            'over50',
            sum(t > 50 for t in lags),
            'gaps',
            studies.triplet(gaps),
            'over30',
            sum(g > 30 for g in gaps),
            'min load ratio',
            round(floor, 4),
            'passed',
            good,
            '/6',
        )
    return passed


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--guest', type=ipaddress.IPv4Address)
    parser.add_argument('--folder', type=Path)
    parser.add_argument('--combined', action='store_true')
    args = parser.parse_args()
    path = args.folder or (
        ROOT / 'build/cadence' if args.guest else ROOT / 'submission/evidence/cadence'
    )
    if args.combined and not args.folder:
        path = path.parent / 'combined'
    if args.guest:
        capture(args.guest, path.resolve(), args.combined)
    print('Eligible writer/observer configurations', check(path, args.combined))
