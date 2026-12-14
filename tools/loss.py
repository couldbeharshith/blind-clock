"""Verify independent producer exits through an ordinary v2 subscriber."""

import argparse
import ipaddress
import random
import re
import hashlib
import json
from collections import defaultdict
import studies

LABELS = [f'{mode}-{n}-{r}' for mode in ('idle', 'busy') for n in (2, 32) for r in range(1, 4)]
random.Random(7461).shuffle(LABELS)
PAIRS = [f'busy-32-{r}-p{p}' for r in range(1, 7) for p in ((10, 11) if r % 2 else (11, 10))]


def integers(path):
    return [{key: int(value) for key, value in row.items()} for row in studies.rows(path)]


def fingerprint(path):
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def index(folder, labels):
    files = ['queue.csv', 'sha256.txt'] + [
        label + suffix for label in labels for suffix in ('.csv', '-peer.csv')
    ]
    files += sorted(p.name for p in folder.glob('adapter*.csv'))
    sources = [
        'tests/loss.c',
        'src/server.c',
        'src/client.c',
        'src/engine.c',
        'include/service.h',
        'include/blindclock.h',
        'tests/latency.c',
        'tests/queue.h',
        'tests/crossings.c',
        'tests/trajectories.h',
        'include/selection.h',
        'tests/fleet.csv',
    ]
    hashes = {name: fingerprint(folder / name) for name in files}
    source = {name: fingerprint(studies.ROOT / name) for name in sources}
    digest = hashlib.sha256(json.dumps([source, hashes], sort_keys=True).encode()).hexdigest()
    return dict(run=digest, source=source, files=hashes)


def seal(folder, labels):
    (folder / 'run.json').write_text(json.dumps(index(folder, labels), indent=2) + '\n')


def within_exit(rows, times):
    return [
        b - a
        for row in rows
        for a, b in zip(times, times[1:])
        if row['reaped'] <= a and b <= row['done']
    ]


def check(folder, budget, peer_budget, paired=False, report=None):
    if not __debug__:
        raise RuntimeError('Assertions required')
    manifest = (folder / 'sha256.txt').read_text().splitlines()
    names = ('blindclockd', 'bc-latency', 'bc-loss', 'bc-queue')
    assert len(manifest) == len(names)
    for line, name in zip(manifest, names):
        assert re.fullmatch('[0-9a-f]{64}  ' + re.escape(name), line)
    queue = studies.rows(folder / 'queue.csv')
    crossings = studies.rows(studies.ROOT / 'submission/evidence/studies/crossings.csv')
    assert len(queue) == len(crossings) == 6
    for q, c in zip(queue, crossings):
        assert (q['loss'], q['rule'], q['attention_correct']) == (
            c['loss'],
            c['rule'],
            c['correct'],
        )
        assert 0 < int(q['episodes']) <= int(c['false_ticks'])
        assert 100 <= int(q['longest_ms']) <= 7400
        assert 0 <= int(q['earliest_correct']) <= int(c['ranked'])
    groups = defaultdict(list)
    violations = []
    pids = set()
    last = 0
    for label in PAIRS if paired else LABELS:
        mode, n, *suffix = label.split('-')
        if paired:
            mode = suffix[-1]
        rows = integers(folder / (label + '.csv'))
        peer = integers(folder / (label + '-peer.csv'))
        assert [r['seq'] for r in rows] == list(range(1, 13)), label
        assert [r['seq'] for r in peer] == list(range(1, len(peer) + 1)), label
        times = [r['completed'] for r in peer]
        assert len(times) > 12 and times[0] >= last and times[0] <= rows[0]['reaped']
        assert all(b - a >= 4 for a, b in zip(times, times[1:])), label
        for j, (a, b) in enumerate(zip(times, times[1:])):
            if b - a > peer_budget:
                violations.append(
                    dict(
                        batch=label,
                        gate='peer',
                        first=j + 1,
                        last=j + 2,
                        start_ms=a,
                        end_ms=b,
                        over_ms=b - a - peer_budget,
                    )
                )
        for r in rows:
            if r['done'] - r['deadline'] > budget:
                violations.append(
                    dict(
                        batch=label,
                        gate='observer',
                        first=r['seq'],
                        last=r['seq'],
                        start_ms=r['deadline'],
                        end_ms=r['done'],
                        over_ms=r['done'] - r['deadline'] - budget,
                    )
                )
        gap, j = max((b - a, j) for j, (a, b) in enumerate(zip(times, times[1:])))
        if gap > peer_budget:
            print(
                f'{label} worst peer {j+1}->{j+2} at {times[j]}..{times[j+1]} ms, over by {gap-peer_budget} ms'
            )
        worst = max(rows, key=lambda r: r['done'] - r['deadline'])
        over = worst['done'] - worst['deadline'] - budget
        if over > 0:
            print(
                label,
                'worst exit',
                worst['seq'],
                'interval',
                worst['deadline'],
                worst['done'],
                'over by',
                over,
                'ms',
            )
        prev = 0
        for r in rows:
            assert r['pid'] > 0 and r['pid'] not in pids and r['tracks'] == int(n)
            pids.add(r['pid'])
            assert last < r['reaped'] < r['deadline'] <= r['read'] <= r['done']
            assert r['reaped'] <= r['wake'] <= r['read'] and r['done'] - r['reaped'] < 1000
            assert r['failures'] == 0 and r['impaired'] == 1 and r['peer_mask'] == 8
            assert prev < r['peer_seq'] <= len(peer)
            # The response may be visible before the writer thread resumes.
            if r['peer_seq'] >= 2:
                assert times[r['peer_seq'] - 2] <= r['read'], label
            assert last <= r['deadline'] - 150 <= r['reaped'], label
            if r['peer_seq'] < len(times):
                assert times[r['peer_seq']] >= r['read']
            assert 0 < r['deadline'] - r['reaped'] <= 150
            assert r['possible8'] == 1 << 13 and r['unknown8'] == 2**32 - 1
            prev = r['peer_seq']
            last = r['done']
        groups[mode, n].append((rows, times))
    saved = json.loads((folder / 'run.json').read_text())
    assert saved == index(
        folder, PAIRS if paired else LABELS
    ), 'capture or measured source differs from run.json'
    print('Run', saved['run'][:16])
    failures = []
    for key, runs in sorted(groups.items()):
        lag = [r['done'] - r['deadline'] for rows, _ in runs for r in rows]
        gaps = [b - a for _, t in runs for a, b in zip(t, t[1:])]
        late = sum(v > budget for v in lag)
        stalled = sum(v > peer_budget for v in gaps)
        print(
            *key,
            'exits',
            len(lag),
            'read p50/p99/max',
            studies.triplet(lag),
            'peer gaps',
            len(gaps),
            'p50/p99/max',
            studies.triplet(gaps),
            'observer late',
            late,
            'peer late',
            stalled,
        )
        if late or stalled:
            failures.append('/'.join(key))
        if paired:
            windows = [within_exit(rows, t) for rows, t in runs]
            during = [gap for batch in windows for gap in batch]
            print(
                '  active duration ms',
                sum(t[-1] - t[0] for _, t in runs),
                'post-exit gaps',
                len(during),
                'max',
                max(during, default=None),
                'late',
                sum(g > peer_budget for g in during),
                'per batch',
                [sum(g > peer_budget for g in batch) for batch in windows],
            )
            print(
                '  peer violations per batch',
                [sum(b - a > peer_budget for a, b in zip(t, t[1:])) for _, t in runs],
            )
    print('Verified', len(pids), 'distinct exits, retained cell and healthy peer')
    if report:
        verdict = dict(
            run=saved['run'],
            passed=not failures,
            observer_ms=budget,
            peer_ms=peer_budget,
            exits=len(pids),
            failed_groups=failures,
            violations=violations,
        )
        report.parent.mkdir(parents=True, exist_ok=True)
        with report.open('x') as f:
            json.dump(verdict, f, indent=2)
    if failures:
        raise SystemExit('FAIL acceptance budget exceeded in ' + ', '.join(failures))
    print('PASS observer and peer budgets')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--guest', type=ipaddress.IPv4Address)
    parser.add_argument('--folder', type=studies.Path)
    parser.add_argument('--budget-ms', type=int, default=50)
    parser.add_argument('--peer-ms', type=int, default=50)
    parser.add_argument(
        '--paired', action='store_true', help='compare client process priorities 10 and 11'
    )
    parser.add_argument(
        '--report', type=studies.Path, help='write a new JSON verdict including each breach'
    )
    args = parser.parse_args()
    folder = args.folder or (
        studies.ROOT / 'build/loss' if args.guest else studies.ROOT / 'submission/evidence/loss'
    )
    if args.paired and not args.folder:
        folder = folder / 'paired'
    if args.guest:
        studies.capture(args.guest, folder.resolve(), PAIRS if args.paired else LABELS)
        seal(folder, PAIRS if args.paired else LABELS)
    check(folder, args.budget_ms, args.peer_ms, args.paired, args.report)
