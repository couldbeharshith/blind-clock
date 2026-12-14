"""BC-GATE-1. Independent point labels and a frozen I-80 horizon for each rule."""

import argparse
from collections import defaultdict
import csv
import gzip
import ipaddress
import json
from pathlib import Path
import subprocess
import uuid
import studies
import study_build

ROOT = studies.ROOT
SITES = ('i-80', 'us-101', 'lankershim')
RULES = ('retain', 'drop', 'velocity')


def collect(ip, folder, persistent=False):
    folder.mkdir(parents=True, exist_ok=False)
    opts = studies.pinned_options()
    remote = '/tmp/gate-' + uuid.uuid4().hex
    host = 'root@' + str(ip)
    cmd = ['ssh', *opts, host]
    image = ROOT / 'build' / ('bc-persistent' if persistent else 'bc-gate')
    subprocess.run([*cmd, 'mkdir ' + remote], cwd=ROOT, check=True)
    study_build.prepare(folder, [image], 'gate.py')
    studies.write_manifest([image], folder)
    subprocess.run(['scp', '-O', *opts, image, host + ':' + remote + '/'], cwd=ROOT, check=True)
    for site in SITES:
        fixture = ROOT / 'tests' / (site + '-gate.csv.gz')
        (folder / 'gate.csv').write_bytes(gzip.decompress(fixture.read_bytes()))
        subprocess.run(
            ['scp', '-O', *opts, folder / 'gate.csv', host + ':' + remote + '/'],
            cwd=ROOT,
            check=True,
        )
        data = subprocess.check_output(
            [*cmd, f'cd {remote} && chmod +x {image.name} && ./{image.name}'],
            cwd=ROOT,
            timeout=90,
        )
        (folder / (site + '.csv.gz')).write_bytes(gzip.compress(data, mtime=0))


def load(folder, site):
    with gzip.open(ROOT / 'tests' / (site + '.csv.gz'), 'rt') as f:
        prior = {int(r[0]) for r in csv.reader(f)}
    truth = {}
    with gzip.open(ROOT / 'tests' / (site + '-gate.csv.gz'), 'rt') as f:
        for row in csv.reader(f):
            key = tuple(map(int, row[:2]))
            assert key[1] not in prior and key not in truth and len(row) == 102
            truth[key] = [
                j
                for j, (x, y) in enumerate(zip(row[2::2], row[3::2]))
                if 0 <= float(x) <= 20 and abs(float(y)) <= 1.75
            ]
    predictions = defaultdict(list)
    with gzip.open(folder / (site + '.csv.gz'), 'rt') as f:
        for row in csv.DictReader(f):
            key = int(row['block']), int(row['id'])
            assert int(row['t']) == 10 + len(predictions[key])
            values = [int(row[k]) for k in RULES]
            assert all(v == -1 or 0 <= v < 2000 and v % 50 == 0 for v in values)
            assert values[1] in (-1, values[0])
            predictions[key].append(values)
    assert truth.keys() == predictions.keys() and all(
        len(p) == 20 for p in predictions.values()
    )
    return [
        (
            min(ts, default=50),
            [any(t <= j <= t + 20 for j in ts) for t in range(10, 30)],
            predictions[k],
        )
        for k, ts in truth.items()
    ]


def score(data, rule, horizon):
    neg = false = events = miss = lead = at_start = episodes = longest = 0
    for first, labels, entries in data:
        run = best = 0
        for t, (positive, row) in enumerate(zip(labels, entries), 10):
            warning = 0 <= row[rule] < horizon
            neg += not positive
            if warning and not positive:
                episodes += not run
                false += 1
                run += 100
                longest = max(longest, run)
            else:
                run = 0
            if warning and 30 <= first < 50 and first - t <= 20:
                best = max(best, (first - t) * 100)
        if 30 <= first < 50:
            events += 1
            miss += best == 0
            lead += best
            at_start += best == 2000
    return dict(
        horizon=horizon,
        windows=len(data),
        negative=neg,
        false=false,
        episodes=episodes,
        longest_ms=longest,
        events=events,
        missed=miss,
        lead_sum=lead,
        at_start=at_start,
    )


def analyze(folder):
    thresholds = {}
    result = {}
    for site in SITES:
        data = load(folder, site)
        result[site] = {}
        for i, name in enumerate(RULES):
            if name not in thresholds:
                assert site == SITES[0]
                curve = [score(data, i, h) for h in range(0, 2001, 50)]
                thresholds[name] = max(
                    r['horizon'] for r in curve if 20 * r['false'] <= r['negative']
                )
            result[site][name] = [score(data, i, h) for h in [thresholds[name], 2000]]
    return result


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser()
    parser.add_argument('--guest', type=ipaddress.IPv4Address)
    parser.add_argument('--folder', type=Path)
    parser.add_argument('--persistent', action='store_true')
    args = parser.parse_args()
    folder = args.folder or (
        ROOT / 'build/gate' if args.guest else ROOT / 'submission/evidence/gate'
    )
    if args.persistent and not args.folder:
        folder = folder.parent / 'persistent'
    if args.guest:
        collect(args.guest, folder.resolve(), args.persistent)
    totals = analyze(folder)
    if args.guest:
        (folder / 'results.json').write_text(json.dumps(totals, indent=2) + '\n')
    else:
        assert totals == json.loads((folder / 'results.json').read_text())
    for site, rules in totals.items():
        for name, rows in rules.items():
            print(site, name, *[list(row.values()) for row in rows])
