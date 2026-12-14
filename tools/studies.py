"""Reproduce the supplemental QNX studies or audit a saved capture offline."""

import argparse
import study_build
import csv
import gzip
import hashlib
import ipaddress
import math
from pathlib import Path
import re
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[1]
MODES = ('idle', 'busy', 'raised')
SITES = ('i-80', 'us-101', 'lankershim')
BINS = ('bc-probe-server', 'bc-reaction', 'bc-latency', 'bc-policy', 'bc-crossings')


def pinned_options():
    return [
        '-i',
        Path.home() / '.ssh/bc-vmware',
        '-o',
        'BatchMode=yes',
        '-o',
        'IdentitiesOnly=yes',
        '-o',
        'StrictHostKeyChecking=yes',
        '-o',
        'UserKnownHostsFile=build/known',
        '-c',
        'aes128-ctr',
        '-o',
        'MACs=hmac-sha2-256',
    ]


def capture(ip, folder, loss_labels=None):
    folder.mkdir(parents=True, exist_ok=False)
    options = pinned_options()
    host = 'root@' + str(ip)
    remote = '/tmp/bc-' + uuid.uuid4().hex

    def run(command):
        subprocess.run(['ssh', *options, host, command], cwd=ROOT, check=True, timeout=480)

    def send(files, path):
        subprocess.run(
            ['scp', '-O', *options, *files, host + ':' + path + '/'], cwd=ROOT, check=True
        )

    run('mkdir ' + remote)
    if loss_labels:
        files = [
            ROOT / 'build' / name
            for name in ('blindclockd', 'bc-latency', 'bc-loss', 'bc-queue')
        ]
        study_build.prepare(folder, files, 'loss.sh')
        send([*files, 'tools/loss.sh', 'tests/fleet.csv'], remote)
        run(
            f'cd {remote} && chmod +x bc-* blindclockd && ./bc-queue > queue.csv && sh loss.sh '
            + ' '.join(loss_labels)
        )
        subprocess.run(
            [
                'scp',
                '-O',
                *options,
                host + ':' + remote + '/*-*-*.csv',
                host + ':' + remote + '/queue.csv',
                folder,
            ],
            cwd=ROOT,
            check=True,
        )
        write_manifest(files, folder)
        print('Guest capture retained at', remote)
        return
    files = [ROOT / 'build' / b for b in BINS]
    study_build.prepare(folder, files, 'reaction.sh')
    send([*files, 'tools/reaction.sh', 'tests/fleet.csv'], remote)
    run(
        f'cd {remote} && chmod +x bc-* && sh reaction.sh && '
        './bc-crossings > crossings.csv && ./bc-policy > policy.csv'
    )
    names = ['crossings.csv', 'policy.csv'] + [
        m + ext for m in MODES for ext in ('.csv', '.log')
    ]
    for site in SITES:
        local = folder / site
        local.mkdir()
        (local / 'fleet.csv').write_bytes(
            gzip.decompress((ROOT / 'tests' / (site + '.csv.gz')).read_bytes())
        )
        run(f'mkdir {remote}/{site}')
        send([local / 'fleet.csv'], remote + '/' + site)
        run(f'cd {remote}/{site} && ../bc-policy --transfer > ../{site}.csv')
        names.append(site + '.csv')
    for name in names:
        subprocess.run(
            ['scp', '-O', *options, host + ':' + remote + '/' + name, folder],
            cwd=ROOT,
            check=True,
        )
    write_manifest(files, folder)
    print('Guest capture retained at', remote)


def write_manifest(files, folder):
    (folder / 'sha256.txt').write_text(
        ''.join(
            hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n' for p in files
        )
    )


def rows(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def triplet(values):
    a = sorted(values)
    return '/'.join(str(a[math.ceil(len(a) * p) - 1]) for p in (0.5, 0.99, 1))


def check(folder, budget, peer_budget=50):
    if not __debug__:
        raise RuntimeError('Run with Python assertions enabled')
    failed = peer_failed = False
    reference = ROOT / 'submission/evidence/studies'
    manifest = (folder / 'sha256.txt').read_text().splitlines()
    assert len(manifest) == len(BINS)
    for name, line in zip(BINS, manifest):
        assert re.fullmatch('[0-9a-f]{64}  ' + re.escape(name), line), name
    for mode in MODES:
        data = [{k: int(v) for k, v in row.items()} for row in rows(folder / (mode + '.csv'))]
        assert [r['seq'] for r in data] == list(range(1, 121))
        last = 0
        for r in data:
            assert (
                last + 150
                <= r['deadline']
                <= r['dispatch']
                <= r['read']
                <= r['done']
                < r['deadline'] + 500
            )
            assert last <= r['wake'] <= r['read'] and r['tick'] in (0, 1)
            assert r['failures'] == 0 and r['priority'] == (11 if mode == 'raised' else 10)
            last = r['done']
        late = sum(r['done'] - r['deadline'] > budget for r in data)
        failed |= bool(late)
        writer = (folder / (mode + '.log')).read_text().strip()
        stats = re.fullmatch(r'writes=(\d+) gaps_over_40ms=(\d+) max_gap_ms=(\d+)', writer)
        assert stats and int(stats[1]) > 120
        assert 0 <= int(stats[2]) < int(stats[1]) and (int(stats[3]) > 40) == bool(
            int(stats[2])
        )
        peer_failed |= int(stats[3]) > peer_budget
        print(
            mode,
            'n=120',
            'pulse=' + str(sum(r['tick'] for r in data)),
            'wake_before_dispatch=' + str(sum(r['wake'] < r['dispatch'] for r in data)),
            *(
                key + '=' + triplet(r[key] - r['deadline'] for r in data)
                for key in ('dispatch', 'wake', 'done')
            ),
            f'over_{budget}ms={late}',
            writer,
        )
    crossing = rows(folder / 'crossings.csv')
    assert [(r['loss'], r['rule']) for r in crossing] == [
        (str(i), m) for i in (0, 1) for m in ('hold', 'drop', 'retain')
    ]
    for r in crossing:
        assert 0 <= int(r['missed']) <= int(r['events']) and int(r['ticks']) == 7400
        assert 0 <= int(r['correct']) <= int(r['ranked']) <= 7400
        assert 0 <= int(r['false_ticks']) <= int(r['negative_ticks']) <= 29600
        assert 0 <= int(r['degraded']) <= 7400
        hits = int(r['events']) - int(r['missed'])
        assert hits * 100 <= int(r['lead_sum_ms']) <= hits * 2000
    for name in ('crossings', 'policy', *SITES):
        path = name + '.csv'
        assert rows(folder / path) == rows(reference / path), (
            'deterministic replay mismatch in ' + path
        )
    for site in ('policy', *SITES):
        fixed, speed, bc = rows(folder / (site + '.csv'))
        assert [(r['rule'], r['cut']) for r in (fixed, speed, bc)] == [
            ('ms', '200'),
            ('cm', '5'),
            ('blindclock', '0'),
        ]
        for r in (fixed, speed, bc):
            assert 0 <= int(r['escapes']) <= int(r['test_issued'])
            assert 0 <= int(r['errors']) <= int(r['test_issued']) <= int(r['test_n']) == 807000
        print(
            site,
            'issued/errors',
            *(r['test_issued'] + '/' + r['errors'] for r in (fixed, speed, bc)),
        )
    print(
        'Observer',
        budget,
        'ms',
        'FAIL' if failed else 'PASS',
        '| peer',
        peer_budget,
        'ms',
        'FAIL' if peer_failed else 'PASS',
    )
    if failed or peer_failed:
        raise SystemExit('FAIL acceptance budget exceeded')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--guest', type=ipaddress.IPv4Address)
    parser.add_argument('--folder', type=Path)
    parser.add_argument('--budget-ms', type=int, default=50)
    parser.add_argument('--peer-ms', type=int, default=50)
    args = parser.parse_args()
    folder = args.folder or (
        ROOT / 'build' / 'studies' if args.guest else ROOT / 'submission/evidence/studies'
    )
    if args.guest:
        capture(args.guest, folder.resolve())
    check(folder, args.budget_ms, args.peer_ms)
